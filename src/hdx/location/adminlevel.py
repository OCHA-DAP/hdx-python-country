import logging
import re
import warnings
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any, NamedTuple

from hdx.utilities.dictandlist import dict_of_sets_add
from hdx.utilities.matching import (
    RapidFuzzMatcher,
    multiple_replace,
    resolve_name_parts,
)
from hdx.utilities.retriever import Retrieve
from hdx.utilities.text import normalise

from hdx.location.country import Country

logger = logging.getLogger(__name__)


class _RepairIndex(NamedTuple):
    """P-codes that legacy p-code length repair is made against."""

    pcodes: set[str]
    lengths: dict[str, int]  # p-code length by country
    zeroes: dict[str, set[int]]  # positions of zeroes in p-codes by country
    parent_check: dict[str, set[str]]  # legacy p-codes by country for parent checks


class _LegacyReading(NamedTuple):
    """An input p-code read as a legacy p-code."""

    pcode: str | None  # current p-code, None if no translation or an ambiguous one
    legacy_pcode: str
    method: str | None = None  # how length was repaired, None if exact


class AdminLevel:
    """AdminLevel class which takes in p-codes and then maps names to those
    p-codes with fuzzy matching if necessary.

    The dictionary admin_config, which defaults to an empty dictionary, can
    have the following optional keys:
    countries_fuzzy_try are countries (iso3 codes) for which to try fuzzy
    matching. Default is all countries.
    admin_name_mappings is a dictionary of mappings from name to p-code (for
    where fuzzy matching fails)
    admin_name_replacements is a dictionary of textual replacements to try when
    fuzzy matching
    admin_fuzzy_dont is a list of names for which fuzzy matching should not be
    tried

    The admin_level_overrides parameter allows manually overriding the returned
    admin level for given countries. It is a dictionary with iso3s as keys and
    admin level numbers as values.

    The retriever parameter accepts an object of type Retrieve (or inherited
    classes). It is used to allow either that admin data from urls is saved
    to files or to enable already saved files to be used instead of downloading
    from urls.

    The fuzzy name matcher that fuzzy_pcode tries last is
    hdx.utilities.matching.RapidFuzzMatcher with its place_name_scorer.

    Args:
        admin_config: Configuration dictionary. Defaults to {}.
        admin_level: Admin level. Defaults to 1.
        admin_level_overrides: Countries at other admin levels.
        retriever: Retriever object to use for loading/saving files.
    """

    pcode_regex = re.compile(r"^([a-zA-Z]{2,3})(\d+)$")
    # some countries have letters after the first digit eg. IQG08Q02, MMR015S002
    legacy_pcode_regex = re.compile(r"^[a-zA-Z]{2,3}\d[a-zA-Z0-9]*$")
    pcode_dotted_regex = re.compile(r"^([a-zA-Z]{3})((?:\.\d+)+)$")
    new_pcode_regex = re.compile(r"^([a-zA-Z]{3})(\.?\d+(?:\.\d+)*)$")
    _admin_url_default = "https://data.humdata.org/dataset/cb963915-d7d1-4ffa-90dc-31277e24406f/resource/abc9bb55-c389-4221-9fa8-25b1d21df415/download/global_pcodes_adm_1_2.csv"
    admin_url = _admin_url_default
    admin_all_pcodes_url = "https://data.humdata.org/dataset/cb963915-d7d1-4ffa-90dc-31277e24406f/resource/71a63c2f-ba2f-4fef-8bf9-e4259dc41610/download/global_pcodes.csv"
    legacy_admin_url = "https://data.humdata.org/dataset/cb963915-d7d1-4ffa-90dc-31277e24406f/resource/989adbb0-40e5-4ef6-8288-c9b1d401a5d1/download/legacy_global_pcodes_adm_1_2.csv"
    legacy_admin_all_pcodes_url = "https://data.humdata.org/dataset/cb963915-d7d1-4ffa-90dc-31277e24406f/resource/6fccf067-63fe-44b9-bb99-ef3b57fa3218/download/legacy_global_pcodes.csv"
    legacy_formats_url = "https://data.humdata.org/dataset/cb963915-d7d1-4ffa-90dc-31277e24406f/resource/f3291c38-a12d-4268-bd8e-162e5cfa7f77/download/legacy_global_pcode_lengths.csv"

    def __init__(
        self,
        admin_config: dict | None = None,
        admin_level: int = 1,
        admin_level_overrides: dict | None = None,
        retriever: Retrieve | None = None,
    ) -> None:
        self._admin_level_overrides = admin_level_overrides or {}
        self._retriever: Retrieve | None = retriever
        admin_config = admin_config or {}
        self._countries_fuzzy_try = admin_config.get("countries_fuzzy_try")
        self._admin_name_mappings = admin_config.get("admin_name_mappings", {})
        self._admin_name_replacements = admin_config.get("admin_name_replacements", {})
        self._admin_fuzzy_dont = admin_config.get("admin_fuzzy_dont", [])
        self._use_parent = False
        self._parent_admins = []
        self._matcher = RapidFuzzMatcher(RapidFuzzMatcher.place_name_scorer)
        self.init_matches_errors()
        self.admin_level = admin_level
        self.pcodes = []
        self.pcode_lengths = {}
        self.name_to_pcode = {}
        self.name_parent_to_pcode = {}
        self.pcode_to_name = {}
        self.pcode_to_iso3 = {}
        self.pcode_to_parent = {}
        self.parent_pcode_to_name = {}
        self.pcode_formats = {}
        self.legacy_to_pcode = {}
        self._legacy_ambiguous = {}  # first p-code by (country, legacy p-code)
        self._ambiguous_inputs = set()
        self._legacy_pcode_to_iso3 = {}
        self._legacy_loaded = False
        self._repair_index = None

    @classmethod
    def looks_like_pcode(cls, string: str) -> bool:
        """Check if a string looks like a p-code using regex matching of format.
        Checks for 2 or 3 letters at start and then a number followed by any
        numbers or letters (legacy format eg. AF0101, IQG08Q02) or a 3 letter
        country iso code and dot separated numbers (eg. AFG.001.001).

        Args:
            string: String to check

        Returns:
            Whether string looks like a p-code
        """
        return bool(
            cls.legacy_pcode_regex.match(string) or cls.pcode_dotted_regex.match(string)
        )

    @classmethod
    def set_default_admin_url(cls, admin_url: str | None = None) -> None:
        """
        Set default admin URL from which to retrieve admin data

        Args:
            admin_url: Admin URL from which to retrieve admin data. Defaults to internal value.

        Returns:
            None
        """
        if admin_url is None:
            admin_url = cls._admin_url_default
        cls.admin_url = admin_url

    def setup_from_iterable(
        self,
        iterable: Iterable[dict],
        countryiso3s: Sequence[str] | None = None,
    ) -> None:
        """
        Setup p-codes from an Iterable such as an Iterator or Sequence

        Args:
            iterable: Iterable such as an Iterator or Sequence
            countryiso3s: Countries to read. Defaults to None (all).

        Returns:
            None
        """
        self._repair_index = None
        if countryiso3s:
            countryiso3s = [countryiso3.upper() for countryiso3 in countryiso3s]
        iterator = iter(iterable)
        row = next(iterator, None)
        if not row:
            return

        def process_row(row):
            admin_level = row.get("Admin Level")
            if admin_level and int(admin_level) != self.admin_level:
                if int(admin_level) == self.admin_level - 1 and row["Name"]:
                    pcode = row["P-Code"].upper()
                    self.parent_pcode_to_name[pcode] = normalise(row["Name"])
                return
            countryiso3 = row["Location"].upper()
            if countryiso3s and countryiso3 not in countryiso3s:
                return
            pcode = row["P-Code"].upper()
            adm_name = row["Name"]
            self.pcode_lengths[countryiso3] = len(pcode)
            self.pcodes.append(pcode)
            if adm_name is None:
                adm_name = ""
            self.pcode_to_name[pcode] = adm_name
            self.pcode_to_iso3[pcode] = countryiso3
            if "." not in pcode:
                self._legacy_pcode_to_iso3[pcode] = countryiso3
            self._add_legacy_pcode(countryiso3, row.get("Legacy P-Code"), pcode)
            if not adm_name:
                logger.error(f"Admin name is blank for pcode {pcode} of {countryiso3}!")
                return

            adm_name = normalise(adm_name)
            name_to_pcode = self.name_to_pcode.get(countryiso3, {})
            name_to_pcode[adm_name] = pcode
            self.name_to_pcode[countryiso3] = name_to_pcode

            if self._use_parent:
                name_parent_to_pcode = self.name_parent_to_pcode.get(countryiso3, {})
                parent = row["Parent P-Code"]
                name_to_pcode = name_parent_to_pcode.get(parent, {})
                name_to_pcode[adm_name] = pcode
                name_parent_to_pcode[parent] = name_to_pcode
                self.name_parent_to_pcode[countryiso3] = name_parent_to_pcode
                self.pcode_to_parent[pcode] = parent

        self._use_parent = "Parent P-Code" in row
        process_row(row)
        for row in iterator:
            process_row(row)

    def _add_legacy_pcode(
        self, countryiso3: str, legacy_pcode: str | None, pcode: str
    ) -> None:
        """Record the mapping from a legacy p-code to the current p-code
        (see docs/decisions/0006). Blank or placeholder legacy codes are
        ignored and legacy codes shared by more than one p-code in a country
        are ambiguous so are never resolved.
        """
        if not legacy_pcode:
            return
        # can be a number if the source infers types eg. Excel
        legacy_pcode = str(legacy_pcode).strip().upper()
        if not self.legacy_pcode_regex.match(legacy_pcode) or legacy_pcode == pcode:
            return
        country_map = self.legacy_to_pcode.setdefault(countryiso3, {})
        key = (countryiso3, legacy_pcode)
        existing = self._legacy_ambiguous.get(key) or country_map.get(legacy_pcode)
        if existing and existing != pcode:
            self._legacy_ambiguous[key] = existing
            country_map.pop(legacy_pcode, None)
            logger.warning(
                f"Legacy p-code {legacy_pcode} of {countryiso3} is ambiguous: "
                f"{existing}, {pcode}"
            )
            return
        if key in self._legacy_ambiguous:
            return
        country_map[legacy_pcode] = pcode
        self._legacy_pcode_to_iso3[legacy_pcode] = countryiso3

    def get_pcode_from_legacy(self, countryiso3: str, legacy_pcode: str) -> str | None:
        """Get the current p-code for a legacy p-code (eg. CD510102 ->
        COD.011.001.002).

        Args:
            countryiso3: ISO3 country code
            legacy_pcode: Legacy P code

        Returns:
            Current P code or None if unknown or ambiguous
        """
        return self.legacy_to_pcode.get(countryiso3, {}).get(legacy_pcode.upper())

    def _resolve_pcode(self, countryiso3: str, pcode: str) -> str | None:
        """Return pcode if it is a known p-code of the country, otherwise
        its current p-code if it is a legacy p-code, otherwise None."""
        if self.pcode_to_iso3.get(pcode) == countryiso3:
            return pcode
        return self.get_pcode_from_legacy(countryiso3, pcode)

    def _get_rows(self, url: Path | str) -> Iterable[dict]:
        """Get rows in dictionary form from a URL using the retriever."""
        if not self._retriever:
            raise ValueError(
                "AdminLevel must be constructed with a valid Retrieve object to use this method!"
            )
        _, iterator = self._retriever.get_tabular_rows(url, dict_form=True)
        return iterator

    def setup_from_url(
        self,
        admin_url: Path | str | None = None,
        countryiso3s: Sequence[str] | None = None,
    ) -> None:
        """
        Setup p-codes from a URL. Defaults to global p-codes dataset on HDX.

        Args:
            admin_url: URL from which to load data. Defaults to global p-codes dataset.
            countryiso3s: Countries to read. Defaults to None (all).

        Returns:
            None
        """
        rows = self._get_rows(admin_url or self.admin_url)
        self.setup_from_iterable(rows, countryiso3s)

    def load_legacy_pcodes_from_iterable(
        self,
        iterable: Iterable[dict],
        countryiso3s: Sequence[str] | None = None,
    ) -> None:
        """
        Load legacy (pre dotted format) p-codes of this admin level from an
        Iterable such as an Iterator or Sequence. They are used to repair the
        length of legacy p-codes (see docs/decisions/0006) and are translated
        to current p-codes using the Legacy P-Code column of the current data
        (so setup_from_url or setup_from_iterable must also be called).

        Args:
            iterable: Iterable such as an Iterator or Sequence
            countryiso3s: Countries to read. Defaults to None (all).

        Returns:
            None
        """
        if countryiso3s:
            countryiso3s = [countryiso3.upper() for countryiso3 in countryiso3s]
        for row in iterable:
            admin_level = row.get("Admin Level")
            if admin_level and int(admin_level) != self.admin_level:
                continue
            countryiso3 = row["Location"].upper()
            if countryiso3s and countryiso3 not in countryiso3s:
                continue
            pcode = row["P-Code"].upper()
            self._legacy_pcode_to_iso3[pcode] = countryiso3
        self._legacy_loaded = True
        self._repair_index = None

    def load_legacy_pcodes(
        self,
        legacy_url: Path | str | None = None,
        countryiso3s: Sequence[str] | None = None,
    ) -> None:
        """
        Load legacy p-codes from a URL. Defaults to the legacy global p-codes
        dataset resources on HDX.

        Args:
            legacy_url: URL from which to load data. Defaults to legacy global p-codes.
            countryiso3s: Countries to read. Defaults to None (all).

        Returns:
            None
        """
        rows = self._get_rows(legacy_url or self.legacy_admin_url)
        self.load_legacy_pcodes_from_iterable(rows, countryiso3s)

    def load_legacy_pcode_formats_from_iterable(self, iterable: Iterable) -> None:
        """
        Load legacy p-code formats from an Iterable such as an Iterator or Sequence

        Args:
            iterable: Iterable such as an Iterator or Sequence

        Returns:
            None
        """
        for row in iterable:
            pcode_format = [int(row["Country Length"])]
            for admin_no in range(1, 4):
                length = row[f"Admin {admin_no} Length"]
                if not length or "|" in length:
                    break
                pcode_format.append(int(length))
            self.pcode_formats[row["Location"]] = pcode_format
        self._repair_index = None

    def load_pcode_formats_from_iterable(self, iterable: Iterable) -> None:
        """Deprecated: use load_legacy_pcode_formats_from_iterable."""
        warnings.warn(
            "load_pcode_formats_from_iterable is deprecated, use "
            "load_legacy_pcode_formats_from_iterable",
            DeprecationWarning,
            stacklevel=2,
        )
        self.load_legacy_pcode_formats_from_iterable(iterable)

    def load_pcode_formats(self, formats_url: Path | str | None = None) -> None:
        """Deprecated: use load_legacy_pcode_formats."""
        warnings.warn(
            "load_pcode_formats is deprecated, use load_legacy_pcode_formats",
            DeprecationWarning,
            stacklevel=2,
        )
        self.load_legacy_pcode_formats(formats_url)

    def load_legacy_pcode_formats(
        self, legacy_formats_url: Path | str | None = None
    ) -> None:
        """
        Load legacy p-code formats from a URL. Defaults to the legacy global
        p-code lengths resource on HDX. Current p-codes have a fixed format so
        these are only used to repair the length of legacy p-codes.

        Args:
            legacy_formats_url: URL from which to load data. Defaults to legacy p-code lengths.

        Returns:
            None
        """
        rows = self._get_rows(legacy_formats_url or self.legacy_formats_url)
        self.load_legacy_pcode_formats_from_iterable(rows)

    def set_parent_admins_from_adminlevels(
        self, adminlevels: list["AdminLevel"]
    ) -> None:
        """
        Set parent admins from AdminLevel objects

        Args:
            adminlevels: List of parent AdminLevel objects

        Returns:
            None
        """
        self._parent_admins = list(adminlevels)

    def _get_parent_pcodes(self, index: int, countryiso3: str) -> set[str] | None:
        """Get the p-codes of the country's parent at index that repair is
        checked against (its legacy ones), resolved at call time. Returns None
        if there is no such parent or it has no legacy p-codes for the country,
        in which case no parent check is made."""
        if index >= len(self._parent_admins):
            return None
        parent_check = self._parent_admins[index]._get_repair_index().parent_check
        return parent_check.get(countryiso3)

    def get_pcode_list(self) -> list[str]:
        """Get list of all pcodes

        Returns:
            List of pcodes
        """
        return self.pcodes

    def get_admin_level(self, countryiso3: str) -> int:
        """Get admin level for country

        Args:
            countryiso3: ISO3 country code

        Returns:
            Admin level
        """
        admin_level = self._admin_level_overrides.get(countryiso3)
        if admin_level:
            return admin_level
        return self.admin_level

    def get_pcode_length(self, countryiso3: str) -> int | None:
        """Get pcode length for country

        Args:
            countryiso3: ISO3 country code

        Returns:
            Country's pcode length or None
        """
        return self.pcode_lengths.get(countryiso3)

    def init_matches_errors(self) -> None:
        """Initialise storage of fuzzy matches, ignored and errors for logging purposes

        Returns:
            None
        """
        self._matches = set()
        self._ignored = set()
        self._errors = set()

    @property
    def legacy_pcodes(self) -> list[str]:
        """Known legacy p-codes: those loaded, those in the Legacy P-Code
        column of the current data and any current p-codes that are themselves
        legacy format."""
        return list(self._legacy_pcode_to_iso3)

    def _get_repair_index(self) -> _RepairIndex:
        """Index of the legacy p-codes that length repair is made against.
        Unless legacy p-codes or formats are loaded, the basic admin 1 length
        conversion is made against the p-codes."""
        if self._repair_index is None:
            pcode_to_iso3 = (
                self._legacy_pcode_to_iso3
                if self._legacy_loaded or self.pcode_formats
                else self.pcode_to_iso3
            )
            lengths = {}
            zeroes = {}
            for pcode, countryiso3 in pcode_to_iso3.items():
                lengths[countryiso3] = len(pcode)
                for x in re.finditer("0", pcode):
                    dict_of_sets_add(zeroes, countryiso3, x.start())
            parent_check = {}
            for pcode, countryiso3 in self._legacy_pcode_to_iso3.items():
                dict_of_sets_add(parent_check, countryiso3, pcode)
            self._repair_index = _RepairIndex(
                set(pcode_to_iso3), lengths, zeroes, parent_check
            )
        return self._repair_index

    def _repair_match(
        self, countryiso3: str, repaired: str, method: str
    ) -> _LegacyReading | None:
        """Translate a repaired legacy p-code to a current p-code. Returns None
        if repaired is not a known p-code."""
        if repaired not in self._get_repair_index().pcodes:
            return None
        pcode = self._resolve_pcode(countryiso3, repaired)
        if not pcode and self._legacy_pcode_to_iso3.get(repaired) != countryiso3:
            return None
        return _LegacyReading(pcode, repaired, method)

    def _log_repair(
        self, countryiso3: str, reading: _LegacyReading, logname: str | None
    ) -> None:
        """Record a match made by repairing the length of a legacy p-code"""
        pcode = reading.pcode
        if logname and pcode and reading.method:
            self._matches.add(
                (logname, countryiso3, pcode, self.pcode_to_name[pcode], reading.method)
            )

    def _read_as_legacy(self, countryiso3: str, pcode: str) -> _LegacyReading | None:
        """Read an upper case p-code as a legacy p-code, repairing its length if
        it is not an exact one. Returns None if there is no legacy reading."""
        match = self.get_pcode_from_legacy(countryiso3, pcode)
        if match or self._legacy_pcode_to_iso3.get(pcode) == countryiso3:
            return _LegacyReading(match, pcode)
        if "." in pcode:
            return None
        return self._repair_legacy_pcode_length(countryiso3, pcode)

    def _read_pcode(
        self, countryiso3: str, pcode: str
    ) -> tuple[_LegacyReading | None, str | None]:
        """Read an upper case p-code both as a legacy p-code and as a current
        format one. The readings conflict if both exist and give different
        current p-codes."""
        legacy = self._read_as_legacy(countryiso3, pcode)
        if legacy and legacy.pcode and not legacy.method:
            # An exact legacy p-code wins over the structural reading of the same
            # string eg. MMR015006 is legacy for MMR.015.004 but reads as MMR.015.006
            return legacy, None
        return legacy, self.convert_new_pcode(countryiso3, pcode)

    def convert_new_pcode(self, countryiso3: str, pcode: str) -> str | None:
        """Standardise a current format p-code (eg. COD.011.001.002) which
        has a 3 letter country code and groups of 3 digits: set upper case,
        insert dots and pad short groups (COD011001002, COD.11.1.2). Returns
        None if the result is not a p-code of the country.

        Args:
            countryiso3: ISO3 country code
            pcode: P code to standardise

        Returns:
            Matched P code or None if no match
        """
        match = self.new_pcode_regex.match(pcode)
        if not match:
            return None
        iso3, digits = match.groups()
        iso3 = iso3.upper()
        if "." in digits:
            groups = digits.lstrip(".").split(".")
        elif len(digits) % 3 == 0:
            groups = [digits[i : i + 3] for i in range(0, len(digits), 3)]
        else:
            return None
        new_pcode = ".".join([iso3] + [group.zfill(3) for group in groups])
        if self.pcode_to_iso3.get(new_pcode) == countryiso3:
            return new_pcode
        return None

    def convert_admin_pcode_length(
        self, countryiso3: str, pcode: str, **kwargs: Any
    ) -> str | None:
        """Standardise pcode length by country and match to a current pcode.
        It is read as a legacy p-code, with its length repaired if it is not an
        exact one (requires that legacy p-codes and formats be loaded eg. using
        load_legacy_pcodes and load_legacy_pcode_formats), and as a current format
        p-code (see convert_new_pcode). If the readings conflict, the one under the
        given parent is returned, or None if that does not decide it (see
        docs/decisions/0006).

        Args:
            countryiso3: ISO3 country code
            pcode: P code to match
            **kwargs: See below
            parent (str): Parent admin code
            logname (str): Log using this identifying name. Defaults to not logging.

        Returns:
            Matched P code or None if no match
        """
        legacy, new_match = self._read_pcode(countryiso3, pcode.upper())
        if not legacy:
            return new_match
        if new_match and legacy.pcode != new_match:
            parent = kwargs.get("parent")
            # The country as parent decides nothing as it is the parent of every
            # admin 1
            if not parent or parent == countryiso3:
                return None
            matches = [
                match
                for match in (legacy.pcode, new_match)
                if match and self.pcode_to_parent.get(match) == parent
            ]
            return matches[0] if len(matches) == 1 else None
        self._log_repair(countryiso3, legacy, kwargs.get("logname"))
        return legacy.pcode

    def get_ambiguous_pcodes(
        self, countryiso3: str, pcode: str
    ) -> tuple[str, str] | None:
        """Get the two p-codes that an undotted p-code could mean if it can be
        read both as a legacy p-code with its length repaired and as a current
        p-code without dots eg. COL005001 is COL.001.001 (legacy CO05001) or
        COL.005.001. An exact legacy p-code is not ambiguous.

        Args:
            countryiso3: ISO3 country code
            pcode: P code to check

        Returns:
            (P code from legacy reading, P code from new reading) or None if not ambiguous
        """
        legacy, new_match = self._read_pcode(countryiso3, pcode.upper())
        if not legacy or not legacy.pcode or not new_match:
            return None
        if legacy.pcode == new_match:
            return None
        return legacy.pcode, new_match

    def get_untranslatable_legacy_pcode(
        self, countryiso3: str, pcode: str
    ) -> str | None:
        """Get the known legacy p-code that a p-code reads as (repairing its
        length if needed) if that legacy p-code has no unique current p-code eg.
        DZA001 is legacy DZ001 which has no translation.

        Args:
            countryiso3: ISO3 country code
            pcode: P code to check

        Returns:
            Legacy P code or None if not a legacy p-code or it can be translated
        """
        legacy = self._read_as_legacy(countryiso3, pcode.upper())
        if legacy and not legacy.pcode:
            return legacy.legacy_pcode
        return None

    def _log_ambiguous(self, countryiso3: str, pcode: str) -> None:
        """Log an unmatched p-code once if it is ambiguous or if it was not read
        as a new p-code because it is a legacy p-code without a translation"""
        if (countryiso3, pcode) in self._ambiguous_inputs:
            return
        legacy, new_match = self._read_pcode(countryiso3, pcode)
        if not legacy or not new_match:
            return
        if legacy.pcode:
            legacy_str = f"{legacy.pcode} (legacy)"
        else:
            legacy_str = (
                f"{legacy.legacy_pcode} (legacy without a unique current p-code)"
            )
        self._ambiguous_inputs.add((countryiso3, pcode))
        logger.warning(
            f"{countryiso3}: Ambiguous p-code {pcode} could be {legacy_str} or {new_match} (new), not matched!"
        )

    def _has_several_readings(
        self, countryiso3: str, prefix: str, digits: str, pcode_format: list[int]
    ) -> bool:
        """Whether digits which are too long can be read as more than one known
        legacy p-code depending on which part has an extra leading zero eg. in ARM
        (1 digit admin 2s), 0101 is AM011 (01, 01) or AM101 (010, 1)."""
        readings = [(prefix, digits)]
        for admin_length in pcode_format[1 : self.admin_level + 1]:
            next_readings = []
            for start, rest in readings:
                next_readings.append((start + rest[:admin_length], rest[admin_length:]))
                if rest[:1] == "0":
                    next_readings.append(
                        (
                            start + rest[1 : admin_length + 1],
                            rest[admin_length + 1 :],
                        )
                    )
            readings = next_readings
        repair_index = self._get_repair_index()
        total_length = sum(pcode_format[: self.admin_level + 1])
        known = {
            start
            for start, rest in readings
            if not rest
            and len(start) == total_length
            and start in repair_index.pcodes
            and start in repair_index.parent_check.get(countryiso3, set())
        }
        return len(known) > 1

    def _repair_legacy_pcode_length(
        self, countryiso3: str, pcode: str
    ) -> _LegacyReading | None:
        """Repair the length of a legacy p-code and translate it to a current
        p-code. Returns None if that does not give a known p-code."""
        match = self.pcode_regex.match(pcode)
        if not match:
            return None
        zeroes = self._get_repair_index().zeroes.get(countryiso3, set())
        pcode_format = self.pcode_formats.get(countryiso3)
        if not pcode_format:
            if self.get_admin_level(countryiso3) == 1:
                return self._repair_admin1_pcode_length(countryiso3, pcode)
            return None
        countryiso, digits = match.groups()
        countryiso_length = len(countryiso)
        if countryiso_length > pcode_format[0]:
            countryiso2 = Country.get_iso2_from_iso3(countryiso3)
            pcode_parts = [countryiso2, digits]
        elif countryiso_length < pcode_format[0]:
            pcode_parts = [countryiso3, digits]
        else:
            pcode_parts = [countryiso, digits]
        new_pcode = "".join(pcode_parts)
        matched = self._repair_match(
            countryiso3, new_pcode, "pcode length conversion-country"
        )
        if matched:
            return matched
        if len(pcode_format) <= self.admin_level:
            # no length for this admin level, so only the country can be repaired
            return None
        total_length = sum(pcode_format[: self.admin_level + 1])
        admin_changes = []
        for admin_no in range(1, self.admin_level + 1):
            len_new_pcode = len(new_pcode)
            if len_new_pcode == total_length:
                break
            admin_length = pcode_format[admin_no]
            pcode_part = pcode_parts[admin_no]
            part_length = len(pcode_part)
            if part_length == admin_length:
                break
            pos = sum(pcode_format[:admin_no])
            if part_length < admin_length:
                if pos in zeroes:
                    pcode_parts[admin_no] = f"0{pcode_part}"
                    admin_changes.append(str(admin_no))
                    new_pcode = "".join(pcode_parts)
                break
            elif part_length > admin_length and admin_no == self.admin_level:
                if pcode_part[0] == "0":
                    pcode_parts[admin_no] = pcode_part[1:]
                    admin_changes.append(str(admin_no))
                    new_pcode = "".join(pcode_parts)
                    break
            candidate = None
            if admin_no < self.admin_level and self._has_several_readings(
                countryiso3, pcode_parts[0], digits, pcode_format
            ):
                return None
            if len_new_pcode < total_length:
                if admin_length > 2 and pos in zeroes:
                    candidate = f"0{pcode_part}"
            elif admin_length <= 2 and pcode_part[0] == "0":
                candidate = pcode_part[1:]
            if candidate is not None:
                parent_pcodes = self._get_parent_pcodes(admin_no - 1, countryiso3)
                parent_pcode = "".join(
                    [*pcode_parts[:admin_no], candidate[:admin_length]]
                )
                if (
                    admin_no == self.admin_level
                    or not parent_pcodes
                    or parent_pcode in parent_pcodes
                ):
                    pcode_part = candidate
                    admin_changes.append(str(admin_no))
            pcode_parts[admin_no] = pcode_part[:admin_length]
            pcode_parts.append(pcode_part[admin_length:])
            new_pcode = "".join(pcode_parts)
        admin_changes_str = ",".join(admin_changes)
        return self._repair_match(
            countryiso3,
            new_pcode,
            f"pcode length conversion-admins {admin_changes_str}",
        )

    def convert_admin1_pcode_length(
        self, countryiso3: str, pcode: str, logname: str | None = None
    ) -> str | None:
        """Standardise legacy pcode length by country and match to a current
        pcode. Only works for admin1 pcodes.

        Args:
            countryiso3: ISO3 country code
            pcode: P code for admin one to match
            logname: Identifying name to use when logging. Defaults to None (don't log).

        Returns:
            Matched P code or None if no match
        """
        reading = self._repair_admin1_pcode_length(countryiso3, pcode)
        if not reading:
            return None
        self._log_repair(countryiso3, reading, logname)
        return reading.pcode

    def _repair_admin1_pcode_length(
        self, countryiso3: str, pcode: str
    ) -> _LegacyReading | None:
        """Repair the length of a legacy admin 1 p-code without using formats.
        Returns None if that does not give a known p-code."""
        pcode_length = len(pcode)
        country_pcodelength = self._get_repair_index().lengths.get(countryiso3)
        if not country_pcodelength:
            return None
        if pcode_length == country_pcodelength or pcode_length < 4 or pcode_length > 6:
            return None
        if country_pcodelength == 4:
            pcode = f"{Country.get_iso2_from_iso3(pcode[:3])}{pcode[-2:]}"
        elif country_pcodelength == 5:
            if pcode_length == 4:
                pcode = f"{pcode[:2]}0{pcode[-2:]}"
            else:
                pcode = f"{Country.get_iso2_from_iso3(pcode[:3])}{pcode[-3:]}"
        elif country_pcodelength == 6:
            if pcode_length == 4:
                pcode = f"{Country.get_iso3_from_iso2(pcode[:2])}0{pcode[-2:]}"
            else:
                pcode = f"{Country.get_iso3_from_iso2(pcode[:2])}{pcode[-3:]}"
        else:
            return None
        return self._repair_match(countryiso3, pcode, "pcode length conversion")

    def get_admin_name_replacements(
        self, countryiso3: str, parent: str | None
    ) -> dict[str, str]:
        """Get relevant admin name replacements from admin name replacements
        which is a dictionary of mappings from string to string replacement.
        These can be global or they can be restricted by
        country or parent (if the AdminLevel object has been set up with
        parents). Keys take the form "STRING_TO_REPLACE",
        "AFG|STRING_TO_REPLACE" or "AF01|STRING_TO_REPLACE".

        Args:
            countryiso3: ISO3 country code
            parent: Parent admin code

        Returns:
            Relevant admin name replacements
        """
        relevant_name_replacements = {}
        for key, value in self._admin_name_replacements.items():
            if "|" not in key:
                if key not in relevant_name_replacements:
                    relevant_name_replacements[key] = value
                continue
            prefix, name = key.split("|")
            if parent and prefix == parent:
                if name not in relevant_name_replacements:
                    relevant_name_replacements[name] = value
                continue
            if prefix == countryiso3:
                if name not in relevant_name_replacements:
                    relevant_name_replacements[name] = value
                continue
        return relevant_name_replacements

    def get_admin_fuzzy_dont(self, countryiso3: str, parent: str | None) -> list[str]:
        """Get relevant admin names that should not be fuzzy matched from
        admin fuzzy dont which is a list of strings. These can be global
        or they can be restricted by country or parent. Keys take the form
        "DONT_MATCH", "AFG|DONT_MATCH", or "AF01|DONT_MATCH".

        Args:
            countryiso3: ISO3 country code
            parent: Parent admin code

        Returns:
            Relevant admin names that should not be fuzzy matched
        """
        relevant_admin_fuzzy_dont = []
        for value in self._admin_fuzzy_dont:
            if "|" not in value:
                if value not in relevant_admin_fuzzy_dont:
                    relevant_admin_fuzzy_dont.append(value)
                continue
            prefix, name = value.split("|")
            if parent and prefix == parent and name not in relevant_admin_fuzzy_dont:
                relevant_admin_fuzzy_dont.append(name)
            if prefix == countryiso3:
                if name not in relevant_admin_fuzzy_dont:
                    relevant_admin_fuzzy_dont.append(name)
                continue
        return relevant_admin_fuzzy_dont

    def fuzzy_pcode(
        self,
        countryiso3: str,
        name: str,
        normalised_name: str,
        **kwargs: Any,
    ) -> str | None:
        """Fuzzy match name to pcode

        Args:
            countryiso3: ISO3 country code
            name: Name to match
            normalised_name: Normalised name
            **kwargs: See below
            parent (str): Parent admin code
            logname (str): Log using this identifying name. Defaults to not logging.

        Returns:
            Matched P code or None if no match
        """
        logname = kwargs.get("logname")
        if (
            self._countries_fuzzy_try is not None
            and countryiso3 not in self._countries_fuzzy_try
        ):
            if logname:
                self._ignored.add((logname, countryiso3))
            return None
        if self._use_parent:
            parent = kwargs.get("parent")
        else:
            parent = None
        if not parent:
            name_to_pcode = self.name_to_pcode.get(countryiso3)
            if not name_to_pcode:
                if logname:
                    self._errors.add((logname, countryiso3))
                return None
        else:
            name_parent_to_pcode = self.name_parent_to_pcode.get(countryiso3)
            if not name_parent_to_pcode:
                if logname:
                    self._errors.add((logname, countryiso3))
                return None
            name_to_pcode = name_parent_to_pcode.get(parent)
            if not name_to_pcode:
                if logname:
                    self._errors.add((logname, countryiso3, parent))
                return None
        alt_normalised_name = multiple_replace(
            normalised_name,
            self.get_admin_name_replacements(countryiso3, parent),
        )
        pcode = name_to_pcode.get(
            normalised_name, name_to_pcode.get(alt_normalised_name)
        )
        if not pcode and name.lower() in self.get_admin_fuzzy_dont(countryiso3, parent):
            if logname:
                self._ignored.add((logname, countryiso3, name))
            return None
        if not pcode:
            for map_name in name_to_pcode:
                if normalised_name in map_name:
                    pcode = name_to_pcode[map_name]
                    if logname:
                        self._matches.add(
                            (
                                logname,
                                countryiso3,
                                name,
                                self.pcode_to_name[pcode],
                                "substring",
                            )
                        )
                    break
            for map_name in name_to_pcode:
                if alt_normalised_name in map_name:
                    pcode = name_to_pcode[map_name]
                    if logname:
                        self._matches.add(
                            (
                                logname,
                                countryiso3,
                                name,
                                self.pcode_to_name[pcode],
                                "substring",
                            )
                        )
                    break
        if not pcode:
            pcode, is_list = resolve_name_parts(
                name, name_to_pcode, self.parent_pcode_to_name.get(parent)
            )
            if is_list:
                if logname:
                    self._ignored.add((logname, countryiso3, name))
                return None
            if pcode and logname:
                self._matches.add(
                    (logname, countryiso3, name, self.pcode_to_name[pcode], "parts")
                )
        if not pcode:
            map_names = list(name_to_pcode.keys())

            def al_transform_1(name):
                prefix = name[:3]
                if prefix == "al ":
                    return f"ad {name[3:]}"
                elif prefix == "ad ":
                    return f"al {name[3:]}"
                else:
                    return None

            def al_transform_2(name):
                prefix = name[:3]
                if prefix == "al " or prefix == "ad ":
                    return name[3:]
                else:
                    return None

            matching_index = self._matcher.match(
                map_names,
                normalised_name,
                alternative_name=alt_normalised_name,
                transform_possible_names=[al_transform_1, al_transform_2],
            )

            if matching_index is None:
                if logname:
                    self._errors.add((logname, countryiso3, name))
                return None

            map_name = map_names[matching_index]
            pcode = name_to_pcode[map_name]
            if logname:
                self._matches.add(
                    (
                        logname,
                        countryiso3,
                        name,
                        self.pcode_to_name[pcode],
                        "fuzzy",
                    )
                )
        return pcode

    def get_name_mapped_pcode(
        self, countryiso3: str, name: str, parent: str | None
    ) -> str | None:
        """Get pcode from admin name mappings which is a dictionary of mappings
        from name to pcode. These can be global or they can be restricted by
        country or parent (if the AdminLevel object has been set up with
        parents). Keys take the form "MAPPING", "AFG|MAPPING" or
        "AF01|MAPPING".

        Args:
            countryiso3: ISO3 country code
            name: Name to match
            parent: Parent admin code

        Returns:
            P code match from admin name mappings or None if no match
        """
        if parent:
            pcode = self._admin_name_mappings.get(f"{parent}|{name}")
            if pcode is None:
                pcode = self._admin_name_mappings.get(f"{countryiso3}|{name}")
        else:
            pcode = self._admin_name_mappings.get(f"{countryiso3}|{name}")
        if pcode is None:
            pcode = self._admin_name_mappings.get(name)
        return pcode

    def get_pcode(
        self,
        countryiso3: str,
        name: str,
        fuzzy_match: bool = True,
        fuzzy_length: int = 4,
        **kwargs: Any,
    ) -> tuple[str | None, bool]:
        """Get pcode for a given name

        Args:
            countryiso3: ISO3 country code
            name: Name to match
            fuzzy_match: Whether to try fuzzy matching. Defaults to True.
            fuzzy_length: Minimum length for fuzzy matching. Defaults to 4.
            **kwargs: See below
            parent (str): Parent admin code
            logname (str): Log using this identifying name. Defaults to not logging.

        Returns:
            (Matched P code or None if no match, True if exact match or False if not)
        """
        if self._use_parent:
            parent = kwargs.get("parent")
        else:
            parent = None
        if parent:
            # A parent-keyed mapping is trusted even if its p-code has a
            # different parent eg. a pre-split region name
            pcode = self._admin_name_mappings.get(f"{parent}|{name}")
            if pcode:
                pcode = self._resolve_pcode(countryiso3, pcode)
                if pcode:
                    return pcode, True
        pcode = self.get_name_mapped_pcode(countryiso3, name, parent)
        if pcode:
            pcode = self._resolve_pcode(countryiso3, pcode)
        if pcode:
            if parent:
                if self.pcode_to_parent[pcode] == parent:
                    return pcode, True
            else:
                return pcode, True
        if self.looks_like_pcode(name):
            pcode = name.upper()
            if self.pcode_to_iso3.get(pcode) == countryiso3:  # name is a p-code
                return pcode, True
            # name looks like a p-code, but doesn't match p-codes so try
            # translating a legacy p-code or adjusting p-code length
            matched = self.convert_admin_pcode_length(countryiso3, pcode, **kwargs)
            if not matched:
                self._log_ambiguous(countryiso3, pcode)
            return matched, True
        else:
            normalised_name = normalise(name)
            if parent:
                name_parent_to_pcode = self.name_parent_to_pcode.get(countryiso3)
                if name_parent_to_pcode:
                    name_to_pcode = name_parent_to_pcode.get(parent)
                    if name_to_pcode is not None:
                        pcode = name_to_pcode.get(normalised_name)
                        if pcode:
                            return pcode, True
            else:
                name_to_pcode = self.name_to_pcode.get(countryiso3)
                if name_to_pcode is not None:
                    pcode = name_to_pcode.get(normalised_name)
                    if pcode:
                        return pcode, True
            if not fuzzy_match or len(normalised_name) < fuzzy_length:
                return None, True
            pcode = self.fuzzy_pcode(countryiso3, name, normalised_name, **kwargs)
            return pcode, False

    def output_matches(self) -> list[str]:
        """Output log of matches

        Returns:
            List of matches
        """
        output = []
        for match in sorted(self._matches):
            line = f"{match[0]} - {match[1]}: Matching ({match[4]}) {match[2]} to {match[3]} on map"
            logger.info(line)
            output.append(line)
        return output

    def output_ignored(self) -> list[str]:
        """Output log of ignored

        Returns:
            List of ignored
        """
        output = []
        for ignored in sorted(self._ignored):
            if len(ignored) == 2:
                line = f"{ignored[0]} - Ignored {ignored[1]}!"
            else:
                line = f"{ignored[0]} - {ignored[1]}: Ignored {ignored[2]}!"
            logger.info(line)
            output.append(line)
        return output

    def output_errors(self) -> list[str]:
        """Output log of errors

        Returns:
            List of errors
        """
        output = []
        for error in sorted(self._errors):
            if len(error) == 2:
                line = f"{error[0]} - Could not find {error[1]} in map names!"
            else:
                line = (
                    f"{error[0]} - {error[1]}: Could not find {error[2]} in map names!"
                )
            logger.error(line)
            output.append(line)
        return output

    def output_admin_name_mappings(self) -> list[str]:
        """Output log of name mappings. Legacy p-codes are shown with the current
        p-code used, and unknown ones, which are ignored in matching, as warnings.

        Returns:
            List of mappings
        """
        output = []
        for name, pcode in self._admin_name_mappings.items():
            current_pcode = pcode
            if pcode not in self.pcode_to_name:
                countryiso3 = self._legacy_pcode_to_iso3.get(pcode.upper(), "")
                current_pcode = self.get_pcode_from_legacy(countryiso3, pcode)
            if not current_pcode:
                line = f"{name}: {pcode} is not a known p-code so is ignored!"
                logger.warning(line)
            else:
                line = f"{name}: {self.pcode_to_name[current_pcode]} ({current_pcode})"
                if current_pcode != pcode:
                    line = f"{line} from legacy {pcode}"
                logger.info(line)
            output.append(line)
        return output

    def output_admin_name_replacements(self) -> list[str]:
        """Output log of name replacements

        Returns:
            List of name replacements
        """
        output = []
        for name, replacement in self._admin_name_replacements.items():
            line = f"{name}: {replacement}"
            logger.info(line)
            output.append(line)
        return output
