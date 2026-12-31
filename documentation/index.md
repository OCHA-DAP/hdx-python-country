# Summary

The HDX Python Country Library provides utilities to map between country and region
codes and names and to match administrative level names from different sources.
It also provides utilities for foreign exchange enabling obtaining current and historic
FX rates for different currencies.

# Contents

1. [Information](#information)
2. [Countries](#countries)
3. [Administration Level](#administration-level)
4. [Currencies](#currencies)

# Information

The library provides country mappings including ISO 2 and ISO 3 letter codes (ISO 3166)
and regions using live official data from the [UN OCHA](https://vocabulary.unocha.org/)
feed with fallbacks to an internal static file if there is any problem with retrieving
data from the url. (Also it is possible to force the use of the internal static files.)
The UN OCHA feed has regex taken from
[here](https://github.com/konstantinstadler/country_converter/blob/master/country_converter/country_data.tsv).
with improvements contributed back.

It can exact match English, French, Spanish, Russian, Chinese and Arabic. There is a
fuzzy matching for English look up that can handle abbreviations in country names like
Dem. for Democratic and Rep. for Republic.

Mapping administration level names from a source to a given base set is also handled
including fuzzy name matching.

It also provides foreign exchange rates and conversion from amounts in local
currency to USD and vice-versa. The conversion relies on Yahoo Finance, falling
back on [currency-api](https://github.com/fawazahmed0/currency-api) for current rates, and Yahoo Finance falling back
on IMF data via IATI (with interpolation) for historic daily rates.

This library is part of the [Humanitarian Data Exchange](https://data.humdata.org/)
(HDX) project. If you have humanitarian related data, please upload your datasets to
HDX.

The code for the library is [here](https://github.com/OCHA-DAP/hdx-python-country).
The library has detailed API documentation which can be found in the menu at the top.

## Breaking Changes
*load_pcode_formats* is deprecated, use *load_legacy_pcode_formats*.
*set_parent_admins* has been removed, use *set_parent_admins_from_adminlevels*.
*AdminLevel.formats_url* has been removed, use *AdminLevel.legacy_formats_url*.

The global p-codes dataset on HDX now uses dotted p-codes (eg. "COD.011.001.002")
with a "Legacy P-Code" column (eg. "CD510102"), so AdminLevel returns the new
p-codes when set up from it (see docs/decisions/0006). New p-codes have a fixed
format so are standardised structurally (eg. "COD011001002" or "COD.11.1.2" ->
"COD.011.001.002"). Legacy p-codes in *admin_name_mappings* values and in input
names are translated using the Legacy P-Code column, which does not cover every
legacy p-code, and untranslatable ones do not match. Legacy p-code length
repair now needs the legacy p-codes and formats (see *load_legacy_pcodes* and
*load_legacy_pcode_formats*). An undotted p-code that could be a repaired legacy
p-code or a new p-code without dots (eg. "COL005001") is only matched if the parent
supplied decides which it is, otherwise it is logged and not matched. If the legacy
p-code is known but has no translation (eg. "DZA001" is legacy "DZ001"), it is only
matched as a new p-code if that is under the parent supplied (below admin 1), otherwise
it is logged and not matched. Parent p-codes and *admin_name_mappings* keys such as
"AF01|MAPPING" must use the new p-codes.

From 4.2.6, Python 3.11 or later and HDX Python Utilities 4.2.5 or later are required.

From 4.2.4, the AdminLevel matcher parameter is removed and HDX Python Utilities
4.2.3 or later is required.

From 4.2.0, AdminLevel fuzzy matches using RapidFuzzMatcher (with its place_name_scorer)
from HDX Python Utilities rather than Phonetics by default. Names made of parts are
resolved from their parts and lists of names are not fuzzy matched (see Administration
Level). Fuzzy matching is now tried when parent is "" as well as when it is None.

From 4.1.1, HXL hashtags no longer used in AdminLevel class. The header names are used
instead. setup_from_iterable replaces setup_from_admin_info and
setup_from_libhxl_dataset using keys: "Location", "P-Code", "Name" and "Parent P-Code".

From 4.1.0, HXL hashtags no longer used in Country class. The header names are used
instead.

From 4.0.0, Python 3.10 or later is required as well as HDX Python Utilities >= 4. To
continue using HDX Python Country < 4, please pin to HDX Python Utilities < 4.

From 3.9.2, must call Currency.setup before using Currency methods.

From 3.7.5, removed clean_name function. There is now a function normalise in
HDX Python Utilities.

From 3.5.5, after creating an Adminlevel, call either setup_from_admin_info,
setup_from_libhxl_dataset or setup_from_url.

From 3.4.6, Python 3.7 no longer supported

From 3.3.2, major update to foreign exchange code and use of new Yahoo data source

From 3.0.0, only supports Python >= 3.6

Version 2.x.x of the library is a significant change from version 1.x.x which sourced
its data from different feeds (UN Stats and the World Bank). Consequently, although
most of the api calls work the same way in 2.x.x, the ones that return full country
information do so in a different format to 1.x.x. The format they use is a dictionary
using [Humanitarian Exchange Language](https://hxlstandard.org/) (HXL) hashtags as keys.

# Description of Utilities

## Countries

The usage of the country mappings functionality is best illustrated by some examples:

    from hdx.location.country import Country

    Country.countriesdata(include_unofficial=True, use_live=False, country_name_overrides={"PSE": "oPt"})
    # Set up including unofficial alpha2 (eg. AN) and alpha3 codes (eg. XKX)
    # Use non live data from repo and override default country name
    # (Leaving out this step will exclude unofficial alpha codes, use live data and no overrides)
    Country.get_country_name_from_iso3("jpn", use_live=False)  # returns "Japan"
    Country.get_country_name_from_iso3("vEn", formal=True)  # returns "the Bolivarian Republic of Venezuela"
    # uselive=False forces the use of internal files instead of accessing the live feeds.
    # It only needs to be supplied to the first call as the data once loaded is held
    # in internal dictionaries for future use.
    Country.get_country_name_from_iso2("Pl")  # returns "Poland"
    Country.get_iso3_country_code("UZBEKISTAN")  # returns "UZB"
    Country.get_country_name_from_m49(4)  # returns "Afghanistan"

    Country.get_iso3_country_code_fuzzy("Sierra")
    # performs fuzzy match and returns ("SLE", False). The False indicates a fuzzy rather than exact match.
    assert Country.get_iso3_country_code_fuzzy("Czech Rep.")
    # returns ("CZE", False)

    Country.get_country_info_from_iso2("jp")
    # Returns dictionary of country data
    # {
    #     "Admin Level": "0",                     "Appears in DGACM list": "Y",
    #     "Appears in UNTERM list": "Y",          "Arabic Short": "اليابان",
    #     "Chinese Short": "日本",                 "Concatenation": "112 - Japan",
    #     "Currency": "JPY",                      "DGACM Alt Term": None,
    #     "Deprecated": "N",                      "English Formal": "Japan",
    #     "English Short": "Japan",               "French Short": "Japon",
    #     "HPC Tools API ID": "112",              "HPC Tools Alt Term": None,
    #     "Has HRP": None,                        "ID": "112",
    #     "ISO 3166-1 Alpha 2-Codes": "JP",       "ISO 3166-1 Alpha 3-Codes": "JPN",
    #     "ISO Alt Term": None,                   "In GHO": None,
    #     "Independent": "Y",                     "Intermediate Region Code": None,
    #     "Intermediate Region Name": None,       "Latitude": "37.63209801",
    #     "Longitude": "138.0812256",             "M49 Arabic": "اليابان",
    #     "M49 Chinese": "日本",                   "M49 English": "Japan",
    #     "M49 French": "Japon",                  "M49 Russian": "Япония",
    #     "M49 Spanish": "Japón",                 "Preferred Term": "Japan",
    #     "RW API Alt Term": None,                "RW ID": "128",
    #     "RW Short Name": None,                  "Reference Period Start": "1974-01-01",
    #     "Regex": "japan",                       "Region Code": "142",
    #     "Region Name": "Asia",                  "Russian Short": "Япония",
    #     "Spanish Short": "Japón",               "Sub-region Code": "30",
    #     "Sub-region Name": "Eastern Asia",      "World Bank Income Level": "High",
    #     "m49 numerical code": "392",            "x Alpha2 codes": None,
    #     "x Alpha3 codes": None
    # }
    Country.get_countries_in_region("Channel Islands")
    # ["GGY", "JEY"]
    len(Country.get_countries_in_region("Africa"))
    # 60
    Country.get_countries_in_region(13)
    # ["BLZ", "CRI", "GTM", "HND", "MEX", "NIC", "PAN", "SLV"]

## Administration Level

The administration level mappings takes input configuration dictionary,
*admin_config*, which defaults to an empty dictionary.

*admin_config* can have the following optional keys:

*countries_fuzzy_try* are countries (iso3 codes) for which to try fuzzy
matching. Default is all countries.
*admin_name_mappings* is a dictionary of mappings from name to pcode. These can
be global or they can be restricted by country or parent (if the AdminLevel
object has been set up with parents). Keys take the form "MAPPING",
"AFG|MAPPING" or "AF01|MAPPING". A mapping keyed by parent is used even if
its pcode has a different parent (eg. "ET07|Dawuro": "ET1104" where ET07 is a
pre-split region). Other mappings are only used with a parent if the pcode's
parent matches it.
*admin_name_replacements* is a dictionary of textual replacements to try when
fuzzy matching. It maps from string to string replacement. The replacements can
be global or they can be restricted by country or parent (if the AdminLevel
object has been set up with parents). Keys take the form "STRING_TO_REPLACE",
"AFG|STRING_TO_REPLACE" or "AF01|STRING_TO_REPLACE".
*admin_fuzzy_dont* is a list of names for which fuzzy matching should not be
tried

A Retrieve object can be passed in the *retriever* parameter that enables
saving data downloaded to a file or loading previously saved data depending
on how the Retrieve object is configured.

Fuzzy name matching uses RapidFuzzMatcher from HDX Python Utilities with its
place_name_scorer.

Before fuzzy matching, a name made of parts split by separators (",", ";", "/",
":", "&", newline, "and", "et") or a hyphen is resolved from its parts. A name
with two parts where one is the parent's name gives the other part's p-code
(eg. "Falcón, Acosta" with parent Falcón). A list of names (more than two parts,
or two parts that are different admin units, eg. "Kampot & Kep") is not fuzzy
matched.

Once an AdminLevel object is constructed, either *setup_from_iterable* or
*setup_from_url* must be called.

Method *setup_from_iterable* takes an iterable (eg. iterator or sequence) of the form:

    {"Location": "AFG", "P-Code": "AF01", "Name": "Kabul"}
    {"Location": "AFG", "P-Code": "AF0101", "Name": "Kabul", "Parent P-Code": "AF01"}


Dictionaries *pcode_to_name* and *pcode_to_iso3* are populated in the
AdminLevel object. *Parent P-Code* is optional, but if provided enables lookup of
location names by both country and parent rather than just country which should
help with any name clashes. It also results in the population of a dictionary
in the AdminLevel object *pcode_to_parent*.

*setup_from_url* takes a URL which defaults to a resource in the global p-codes
dataset on HDX.

These methods also have optional parameter *countryiso3s* which is a tuple or
list of country ISO3 codes to be read or None if all countries are desired.

Examples of usage:

    AdminLevel.looks_like_pcode("YEM123")  # returns True
    AdminLevel.looks_like_pcode("Yemen")  # returns False
    AdminLevel.looks_like_pcode("YEME123")  # returns False
    adminlevel = AdminLevel(config)
    adminlevel.setup_from_iterable(admin_info, countryiso3s=("YEM",))
    adminlevel.get_pcode("YEM", "YEM030", logname="test")  # returns ("YE30", True)
    adminlevel.get_pcode("YEM", "Al Dhale"e / الضالع")  # returns ("YE30", False)
    adminlevel.get_pcode("YEM", "Al Dhale"e / الضالع", fuzzy_match=False)  # returns (None, True)
    assert admintwo.get_pcode("AFG", "Kabul", parent="AF01") == ("AF0101", True)
    adminlevel.get_pcode("KHM", "Kampot & Kep")  # returns (None, False)
    admintwo.get_pcode("VEN", "Falcón, Acosta", parent="VE11")  # returns ("VE1101", False)

New format p-codes are standardised structurally without any extra data.
Legacy p-codes can be repaired and translated to new p-codes (eg. "NG15" ->
"NGA.015") by loading the legacy p-codes with *load_legacy_pcodes* and
optionally the legacy p-code formats with *load_legacy_pcode_formats*. Both take a URL
that defaults to a legacy resource in the global p-codes dataset on HDX. Without
the formats, only basic admin 1 length conversion is done:

    admintwo.load_legacy_pcodes()
    admintwo.load_legacy_pcode_formats()
    admintwo.get_pcode("YEM", "YEM.020.001")  # returns ("YEM.020.001", True)
    admintwo.get_pcode("YEM", "YEM020001")  # returns ("YEM.020.001", True)
    admintwo.get_pcode("YEM", "YEM30001")  # legacy p-code, returns ("YEM.020.001", True)

The legacy length repair can be further enhanced by supplying parent
AdminLevel objects in a list:

    admintwo.set_parent_admins_from_adminlevels([adminone])
    admintwo.get_pcode("NER", "NE00409")  # returns ("NER.004.009", True)

## Currencies

Various functions support the conversion of monetary amounts to USD. The setup
method must be called once before using any other methods. Note that the
returned values are cached to reduce network usage which means that the
library is unsuited for use where rates are expected to update while the
program is running:

    Currency.setup(fallback_historic_to_current=True, fallback_current_to_static=True, log_level=logging.INFO)
    currency = Country.get_currency_from_iso3("usa")  # returns "USD"
    assert Currency.get_current_rate("usd")  # returns 1
    Currency.get_current_value_in_usd(10, currency)  # returns 10
    gbprate = Currency.get_current_value_in_usd(10, "gbp")
    assert gbprate != 10
    Currency.get_current_value_in_currency(gbprate, "GBP")  # returns 10
    date = parse_date("2020-02-20")
    Currency.get_historic_rate("gbp", date)  # returns 0.7735000252723694
    Currency.get_historic_rate("gbp", parse_date("2020-02-20 00:00:00 NZST"),
                               ignore_timeinfo=False)  # returns 0.76910001039505
    Currency.get_historic_value_in_usd(10, "USD", date)  # returns 10
    Currency.get_historic_value_in_usd(10, "gbp", date)  # returns 13.002210200027791
    Currency.get_historic_value_in_currency(10, "gbp", date)  # returns 7.735000252723694
    Currency.get_historic_rate("gbp", parse_date("2020-02-20 00:00:00 NZST",
                               timezone_handling=2), ignore_timeinfo=False)
    # == 0.76910001039505

Historic daily rates can be made to fall back to current rates if desired (this
is not the default). It is possible to pass in a Retrieve object to
Currency.setup() to allow the downloaded files from the secondary sources to be
saved or previously downloaded files to be reused and to allow fallbacks from
current rates to a static file eg.

    Currency.setup(retriever, ..., fallback_historic_to_current=True, fallback_current_to_static=True)
