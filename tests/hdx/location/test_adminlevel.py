"""location Tests"""

import pytest
from hdx.utilities.base_downloader import DownloadError
from hdx.utilities.downloader import Download
from hdx.utilities.loader import load_yaml
from hdx.utilities.path import temp_dir
from hdx.utilities.retriever import Retrieve

from hdx.location.adminlevel import AdminLevel


class TestAdminLevel:
    @pytest.fixture(scope="function")
    def config(self, fixtures_dir):
        return load_yaml(fixtures_dir / "adminlevel.yaml")

    @pytest.fixture(scope="function")
    def config_parent(self, fixtures_dir):
        return load_yaml(fixtures_dir / "adminlevelparent.yaml")

    @pytest.fixture(scope="function")
    def url(self, fixtures_dir):
        return fixtures_dir / "download-global-pcodes-adm-1-2.csv"

    @pytest.fixture(scope="function")
    def legacy_url(self, fixtures_dir):
        return fixtures_dir / "download-legacy-global-pcodes-adm-1-2.csv"

    @pytest.fixture(scope="function")
    def formats_url(self, fixtures_dir):
        return fixtures_dir / "download-legacy-global-pcode-lengths.csv"

    def test_adminlevel(self, config):
        adminone = AdminLevel(config)
        adminone.setup_from_iterable(config["admin_info"], countryiso3s=("yem",))
        assert len(adminone.get_pcode_list()) == 22
        adminone = AdminLevel(config)
        adminone.setup_from_iterable(config["admin_info"])
        assert adminone.get_admin_level("YEM") == 1
        assert len(adminone.get_pcode_list()) == 433
        assert adminone.get_pcode_length("YEM") == 4
        assert adminone.pcode_to_iso3["YE30"] == "YEM"
        assert adminone.get_pcode("YEM", "YE30", logname="test") == (
            "YE30",
            True,
        )
        assert adminone.get_pcode("YEM", "YEM30", logname="test") == (
            "YE30",
            True,
        )
        assert adminone.get_pcode("YEM", "YEM3000", logname="test") == (
            None,
            True,
        )
        assert adminone.get_pcode("YEM", "YEM030", logname="test") == (
            "YE30",
            True,
        )
        assert adminone.get_pcode("NGA", "NG015", logname="test") == (
            "NG015",
            True,
        )
        assert adminone.get_pcode("NGA", "NG15", logname="test") == (
            "NG015",
            True,
        )
        assert adminone.get_pcode("NGA", "NGA015", logname="test") == (
            "NG015",
            True,
        )
        assert adminone.get_pcode("NER", "NER004", logname="test") == (
            "NER004",
            True,
        )
        assert adminone.get_pcode("NER", "NE04", logname="test") == (
            "NER004",
            True,
        )
        assert adminone.get_pcode("NER", "NE004", logname="test") == (
            "NER004",
            True,
        )
        assert adminone.get_pcode("ABC", "NE004", logname="test") == (
            None,
            True,
        )
        assert adminone.get_pcode("ABC", "BLAH", logname="test") == (
            None,
            False,
        )
        config["countries_fuzzy_try"].append("ABC")
        assert adminone.get_pcode("ABC", "NE004", logname="test") == (
            None,
            True,
        )
        assert adminone.get_pcode("ABC", "BLAH", logname="test") == (
            None,
            False,
        )
        assert adminone.get_pcode("XYZ", "XYZ123", logname="test") == (
            None,
            True,
        )
        assert adminone.get_pcode("XYZ", "BLAH", logname="test") == (
            None,
            False,
        )
        assert adminone.get_pcode("NER", "ABCDEFGH", logname="test") == (
            None,
            False,
        )
        assert adminone.get_pcode("YEM", "Ad Dali", logname="test") == (
            "YE30",
            True,
        )
        assert adminone.get_pcode("YEM", "Ad Dal", logname="test") == (
            "YE30",
            False,
        )
        assert adminone.get_pcode("YEM", "nord", logname="test") == (
            None,
            False,
        )
        assert adminone.get_pcode("NGA", "FCT (Abuja)", logname="test") == (
            "NG015",
            True,
        )
        assert adminone.get_pcode("UKR", "Chernihiv Oblast", logname="test") == (
            "UA74",
            False,
        )
        assert adminone.get_pcode(
            "UKR",
            "Chernihiv Oblast",
            fuzzy_match=False,
            logname="test",
        ) == (
            None,
            True,
        )
        assert adminone.get_pcode("ZWE", "ABCDEFGH", logname="test") == (
            None,
            False,
        )
        output = adminone.output_matches()
        assert output == [
            "test - NER: Matching (pcode length conversion) NER004 to Maradi on map",
            "test - NGA: Matching (pcode length conversion) NG015 to Federal Capital Territory on map",
            "test - UKR: Matching (substring) Chernihiv Oblast to Chernihivska on map",
            "test - YEM: Matching (substring) Ad Dal to Ad Dali on map",
            "test - YEM: Matching (pcode length conversion) YE30 to Ad Dali on map",
        ]
        output = adminone.output_ignored()
        assert output == [
            "test - Ignored ABC!",
            "test - Ignored XYZ!",
            "test - YEM: Ignored nord!",
            "test - Ignored ZWE!",
        ]
        output = adminone.output_errors()
        assert output == [
            "test - Could not find ABC in map names!",
            "test - NER: Could not find ABCDEFGH in map names!",
        ]
        output = adminone.output_admin_name_mappings()
        assert len(output) == 62
        assert output[0] == "Nord-Ouest: North West (HT09)"
        assert output[31] == "Juba Dhexe: Middle Juba (SO27)"
        assert output[61] == "CU Niamey: Niamey (NER008)"

        output = adminone.output_admin_name_replacements()
        assert output == [
            " urban: ",
            "sud: south",
            "ouest: west",
            "est: east",
            "nord: north",
            "': ",
            "/:  ",
            ".:  ",
            " region: ",
            " oblast: ",
        ]

    def test_adminlevel_fuzzy(self, config):
        adminone = AdminLevel(config)
        adminone.setup_from_iterable(config["admin_info"])
        assert adminone.get_pcode("YEM", "Al_Dhale'a", logname="test") == (
            "YE30",
            False,
        )
        assert adminone.get_pcode("YEM", "Al Dali", logname="test") == (
            "YE30",
            False,
        )
        assert adminone.get_pcode("YEM", "Al Dhale'e / الضالع", logname="test") == (
            "YE30",
            False,
        )
        assert adminone.get_pcode("SOM", "Bay", logname="test") == (
            "SO24",
            True,
        )
        output = adminone.output_matches()
        assert output == [
            "test - YEM: Matching (fuzzy) Al Dali to Ad Dali on map",
            "test - YEM: Matching (fuzzy) Al Dhale'e / الضالع to Ad Dali on map",
            "test - YEM: Matching (fuzzy) Al_Dhale'a to Ad Dali on map",
        ]

    def test_adminlevel_list_of_names(self):
        def row(countryiso3, level, pcode, name, parent):
            return {
                "Location": countryiso3,
                "Admin Level": level,
                "P-Code": pcode,
                "Name": name,
                "Parent P-Code": parent,
            }

        rows = [
            row("KHM", 1, "KH07", "Kampot", "KHM"),
            row("KHM", 1, "KH23", "Kep", "KHM"),
            row("SDN", 1, "SD02", "North Darfur", "SDN"),
            row("SDN", 2, "SD02122", "Kutum", "SD02"),
            row("SDN", 2, "SD02124", "Tawila", "SD02"),
            row("VEN", 1, "VE11", "Falcón", "VEN"),
            row("VEN", 2, "VE1101", "Acosta", "VE11"),
            row("VEN", 2, "VE1109", "Falcón", "VE11"),
            row("HTI", 1, "HT05", "Artibonite", "HTI"),
            row("HTI", 2, "HT0541", "Dessalines", "HT05"),
        ]
        adminone = AdminLevel()
        adminone.setup_from_iterable(rows)
        assert adminone.get_pcode("KHM", "Kampot & Kep") == (None, False)
        assert adminone.get_pcode("KHM", "Kampot and Kep") == (None, False)
        assert adminone.get_pcode("KHM", "Kampott") == ("KH07", False)

        admintwo = AdminLevel(admin_level=2)
        admintwo.setup_from_iterable(rows)
        assert admintwo.parent_pcode_to_name["VE11"] == "falcon"
        assert admintwo.get_pcode("SDN", "Kutum, Tawila", parent="SD02") == (
            None,
            False,
        )
        assert admintwo.get_pcode("SDN", "Kutum, Tawila, Kornoi", parent="SD02") == (
            None,
            False,
        )
        # One part is the parent's name
        assert admintwo.get_pcode("VEN", "Falcón, Acosta", parent="VE11") == (
            "VE1101",
            False,
        )
        assert admintwo.get_pcode("VEN", "Falcón, Acosta") == (None, False)
        # Only one part is an admin name, so the whole name is fuzzy matched
        assert admintwo.get_pcode(
            "HTI", "Dessalines/Marchandes", parent="HT05", logname="test"
        ) == ("HT0541", False)
        assert admintwo.output_ignored() == []
        assert admintwo.output_matches() == [
            "test - HTI: Matching (fuzzy) Dessalines/Marchandes to Dessalines on map"
        ]

    def test_adminlevel_parent(self, config_parent):
        admintwo = AdminLevel(config_parent)
        admintwo.countries_fuzzy_try = None
        admintwo.setup_from_iterable(config_parent["admin_info_with_parent"])
        assert admintwo.pcode_to_parent["AF0101"] == "AF01"
        assert admintwo.get_pcode("AFG", "AF0101", logname="test") == (
            "AF0101",
            True,
        )
        assert admintwo.get_pcode("AFG", "AF0101", parent="blah", logname="test") == (
            "AF0101",
            True,
        )
        assert admintwo.get_pcode("AFG", "Kabul", logname="test") == (
            "AF0201",
            True,
        )
        assert admintwo.get_pcode("AFG", "Kabul", parent="AF01", logname="test") == (
            "AF0101",
            True,
        )
        assert admintwo.get_pcode("AFG", "Kabul", parent="blah", logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode("AFG", "Kabul", parent="AF02", logname="test") == (
            "AF0201",
            True,
        )
        assert admintwo.get_pcode("AFG", "Kabull", parent="AF01", logname="test") == (
            "AF0101",
            False,
        )
        assert admintwo.get_pcode("AFG", "Kabull", parent="blah", logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode("AFG", "Kabull", parent="AF02", logname="test") == (
            "AF0201",
            False,
        )
        assert admintwo.get_pcode("ABC", "Kabull", parent="AF02", logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode("AFG", "Kabull", parent="", logname="test") == (
            "AF0201",
            False,
        )

        output = admintwo.output_admin_name_mappings()
        assert output == [
            "MyMapping: Charikar (AF0301)",
            "AFG|MyMapping2: Maydan Shahr (AF0401)",
            "AF05|MyMapping3: Pul-e-Alam (AF0501)",
            "AF05|MyMapping4: Maydan Shahr (AF0401)",
        ]
        assert admintwo.get_pcode("AFG", "MyMapping", logname="test") == (
            "AF0301",
            True,
        )
        assert admintwo.get_pcode(
            "AFG", "MyMapping", parent="AF03", logname="test"
        ) == ("AF0301", True)
        assert admintwo.get_pcode(
            "AFG", "MyMapping", parent="AF04", logname="test"
        ) == (None, False)

        assert admintwo.get_pcode("AFG", "MyMapping2", logname="test") == (
            "AF0401",
            True,
        )
        assert admintwo.get_pcode(
            "AFG", "MyMapping2", parent="AF04", logname="test"
        ) == ("AF0401", True)
        assert admintwo.get_pcode(
            "AFG", "MyMapping2", parent="AF05", logname="test"
        ) == (None, False)

        assert admintwo.get_pcode("AFG", "MyMapping3", logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode(
            "AFG", "MyMapping3", parent="AF05", logname="test"
        ) == ("AF0501", True)
        assert admintwo.get_pcode(
            "AFG", "MyMapping3", parent="AF04", logname="test"
        ) == (None, False)

        assert admintwo.get_pcode(
            "AFG", "MyMapping4", parent="AF05", logname="test"
        ) == ("AF0401", True)
        assert admintwo.get_pcode(
            "AFG", "MyMapping4", parent="AF04", logname="test"
        ) == (None, False)

        # Names are garbled so that only the "qx" replacement, not fuzzy
        # matching, can resolve them. That tests replacement scoping whatever
        # the matcher.
        mbanza = "Mqxbqxaqxnqxzqxa-Nqxgqxuqxnqxgqxu"
        kenge = "Kqxeqxnqxgqxe"
        blantyre = "Bqxlqxaqxnqxtqxyqxrqxe"
        output = admintwo.output_admin_name_replacements()
        assert output == ["qx: "]
        assert admintwo.get_pcode("COD", mbanza, logname="test") == ("CD2013", False)
        assert admintwo.get_pcode("COD", mbanza, parent="CD20", logname="test") == (
            "CD2013",
            False,
        )
        assert admintwo.get_pcode("COD", mbanza, parent="CD19", logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode("COD", kenge, logname="test") == (
            "CD3102",
            False,
        )
        assert admintwo.get_pcode("COD", kenge, parent="CD31", logname="test") == (
            "CD3102",
            False,
        )
        assert admintwo.get_pcode("MWI", blantyre, logname="test") == (
            "MW305",
            False,
        )
        assert admintwo.get_pcode("MWI", blantyre, parent="MW3", logname="test") == (
            "MW305",
            False,
        )

        admintwo._admin_name_replacements = config_parent[
            "alt1_admin_name_replacements"
        ]
        output = admintwo.output_admin_name_replacements()
        assert output == ["COD|qx: "]
        assert admintwo.get_pcode("COD", mbanza, logname="test") == ("CD2013", False)
        assert admintwo.get_pcode("COD", mbanza, parent="CD20", logname="test") == (
            "CD2013",
            False,
        )
        assert admintwo.get_pcode("COD", mbanza, parent="CD19", logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode("COD", kenge, logname="test") == (
            "CD3102",
            False,
        )
        assert admintwo.get_pcode("COD", kenge, parent="CD31", logname="test") == (
            "CD3102",
            False,
        )
        assert admintwo.get_pcode("MWI", blantyre, logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode("MWI", blantyre, parent="MW3", logname="test") == (
            None,
            False,
        )

        admintwo._admin_name_replacements = config_parent[
            "alt2_admin_name_replacements"
        ]
        output = admintwo.output_admin_name_replacements()
        assert output == ["CD20|qx: ", "CD31|qx: "]
        assert admintwo.get_pcode("COD", mbanza, logname="test") == (None, False)
        assert admintwo.get_pcode("COD", mbanza, parent="CD20", logname="test") == (
            "CD2013",
            False,
        )
        assert admintwo.get_pcode("COD", mbanza, parent="CD19", logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode("COD", kenge, logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode("COD", kenge, parent="CD31", logname="test") == (
            "CD3102",
            False,
        )
        assert admintwo.get_pcode("COD", kenge, parent="CD20", logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode("MWI", blantyre, logname="test") == (
            None,
            False,
        )
        assert admintwo.get_pcode("MWI", blantyre, parent="MW3", logname="test") == (
            None,
            False,
        )

    def test_adminlevel_with_url(self, config, url, legacy_url, fixtures_dir):
        with (
            temp_dir(
                "TestAdminLevelWithUrl",
                delete_on_success=True,
                delete_on_failure=False,
            ) as tempdir,
            Download(user_agent="test") as downloader,
        ):
            retriever = Retrieve(
                downloader,
                tempdir,
                fixtures_dir,
                tempdir,
                save=False,
                use_saved=True,
            )
            adminone = AdminLevel(
                config, admin_level_overrides={"YEM": 5}, retriever=retriever
            )
            assert adminone.get_admin_level("YEM") == 5
            with pytest.raises(DownloadError):
                adminone.setup_from_url("fake_url")
            adminone = AdminLevel(config, retriever=retriever)
            AdminLevel.set_default_admin_url()
            assert AdminLevel.admin_url == AdminLevel._admin_url_default
            AdminLevel.set_default_admin_url(url)
            assert AdminLevel.admin_url == url
            adminone.setup_from_url(countryiso3s=("YEM",))
            assert len(adminone.get_pcode_list()) == 22

            adminone = AdminLevel(config, retriever=retriever)
            with pytest.raises(DownloadError):
                adminone.setup_from_url("fake_url")
            retriever = Retrieve(
                downloader,
                tempdir,
                fixtures_dir,
                tempdir,
                save=False,
                use_saved=True,
            )
            adminone = AdminLevel(config, retriever=retriever)
            with pytest.raises(DownloadError):
                adminone.setup_from_url("fake_url")
            adminone.setup_from_url(countryiso3s=("YEM",))
            assert len(adminone.get_pcode_list()) == 22

            adminone = AdminLevel(config, retriever=retriever)
            adminone.setup_from_url()
            adminone.load_legacy_pcodes(legacy_url)
            assert adminone.get_admin_level("YEM") == 1
            assert len(adminone.get_pcode_list()) == 3971
            assert adminone.get_pcode_length("YEM") == 7
            assert adminone.get_pcode("YEM", "YE30", logname="test") == (
                "YEM.020",
                True,
            )
            assert adminone.get_pcode("YEM", "YE30", parent="YEM", logname="test") == (
                "YEM.020",
                True,
            )
            # Exact match of p-code so doesn't need parent
            assert adminone.get_pcode(
                "YEM", "YE30", parent="Blah1", logname="test"
            ) == (
                "YEM.020",
                True,
            )
            assert adminone.get_pcode("YEM", "YEM30", logname="test") == (
                "YEM.020",
                True,
            )
            assert adminone.get_pcode("YEM", "YEM030", logname="test") == (
                "YEM.020",
                True,
            )
            assert adminone.get_pcode("NGA", "NG015", logname="test") == (
                "NGA.015",
                True,
            )
            assert adminone.get_pcode("NGA", "NG15", logname="test") == (
                "NGA.015",
                True,
            )
            assert adminone.get_pcode("NGA", "NGA015", logname="test") == (
                "NGA.015",
                True,
            )
            assert adminone.get_pcode("NER", "NER004", logname="test") == (
                "NER.004",
                True,
            )
            assert adminone.get_pcode("NER", "NE04", logname="test") == (
                "NER.004",
                True,
            )
            assert adminone.get_pcode("NER", "NE004", logname="test") == (
                "NER.004",
                True,
            )
            assert adminone.get_pcode("ABC", "NE004", logname="test") == (
                None,
                True,
            )
            assert adminone.get_pcode("ABC", "NER004", logname="test") == (
                None,
                True,
            )
            assert adminone.get_pcode("ABC", "BLAH", logname="test") == (
                None,
                False,
            )
            config["countries_fuzzy_try"].append("ABC")
            assert adminone.get_pcode("ABC", "NER004", logname="test") == (
                None,
                True,
            )
            assert adminone.get_pcode("ABC", "BLAH", logname="test") == (
                None,
                False,
            )
            assert adminone.get_pcode("XYZ", "XYZ123", logname="test") == (
                None,
                True,
            )
            assert adminone.get_pcode("XYZ", "BLAH", logname="test") == (
                None,
                False,
            )
            assert adminone.get_pcode("NER", "ABCDEFGH", logname="test") == (
                None,
                False,
            )
            assert adminone.get_pcode("YEM", "Ad Dali", logname="test") == (
                "YEM.020",
                True,
            )
            assert adminone.get_pcode("YEM", "Ad Dal", logname="test") == (
                "YEM.020",
                False,
            )
            assert adminone.get_pcode(
                "YEM", "Ad Dal", parent="YEM", logname="test"
            ) == (
                "YEM.020",
                False,
            )
            # Invalid parent means fuzzy matching won't match
            assert adminone.get_pcode(
                "YEM", "Ad Dal", parent="Blah2", logname="test"
            ) == (
                None,
                False,
            )
            assert adminone.get_pcode("YEM", "nord", logname="test") == (
                None,
                False,
            )
            assert adminone.get_pcode("NGA", "FCT (Abuja)", logname="test") == (
                "NGA.015",
                True,
            )
            assert adminone.get_pcode("UKR", "Chernihiv Oblast", logname="test") == (
                "UKR.025",
                False,
            )
            assert adminone.get_pcode("ZWE", "ABCDEFGH", logname="test") == (
                None,
                False,
            )
            output = adminone.output_matches()
            assert output == [
                "test - NER: Matching (pcode length conversion) NER.004 to Maradi on map",
                "test - NGA: Matching (pcode length conversion) NGA.015 to Federal Capital Territory on map",
                "test - UKR: Matching (substring) Chernihiv Oblast to Chernihivska on map",
                "test - YEM: Matching (substring) Ad Dal to Ad Dali' on map",
                "test - YEM: Matching (pcode length conversion) YEM.020 to Ad Dali' on map",
            ]
            output = adminone.output_ignored()
            assert output == [
                "test - Ignored ABC!",
                "test - Ignored XYZ!",
                "test - YEM: Ignored nord!",
                "test - Ignored ZWE!",
            ]
            output = adminone.output_errors()
            assert output == [
                "test - Could not find ABC in map names!",
                "test - NER: Could not find ABCDEFGH in map names!",
                "test - YEM: Could not find Blah2 in map names!",
            ]

    def test_adminlevel_pcode_formats(
        self, config, url, legacy_url, formats_url, fixtures_dir
    ):
        with (
            temp_dir(
                "TestAdminLevelPCodeFormats",
                delete_on_success=True,
                delete_on_failure=False,
            ) as tempdir,
            Download(user_agent="test") as downloader,
        ):
            retriever = Retrieve(
                downloader,
                tempdir,
                fixtures_dir,
                tempdir,
                save=False,
                use_saved=True,
            )
            adminone = AdminLevel(config, retriever=retriever)
            adminone.setup_from_url(admin_url=url)
            adminone.load_legacy_pcodes(legacy_url=legacy_url)
            adminone.load_legacy_pcode_formats(legacy_formats_url=formats_url)
            with pytest.warns(DeprecationWarning, match="load_pcode_formats"):
                adminone.load_pcode_formats(formats_url=formats_url)
            assert adminone.convert_admin_pcode_length("YEM", "YEME123") is None
            assert adminone.get_pcode("YEM", "YE30", logname="test") == (
                "YEM.020",
                True,
            )
            assert adminone.get_pcode("YEM", "YEM30", logname="test") == (
                "YEM.020",
                True,
            )
            assert adminone.get_pcode("YEM", "YEM030", logname="test") == (
                "YEM.020",
                True,
            )
            assert adminone.get_pcode("NGA", "NG015", logname="test") == (
                "NGA.015",
                True,
            )
            assert adminone.get_pcode("NGA", "NG15", logname="test") == (
                "NGA.015",
                True,
            )
            assert adminone.get_pcode("NGA", "NGA015", logname="test") == (
                "NGA.015",
                True,
            )
            assert adminone.get_pcode("NER", "NE004", logname="test") == (
                "NER.004",
                True,
            )
            assert adminone.get_pcode("NER", "NE04", logname="test") == (
                "NER.004",
                True,
            )
            assert adminone.get_pcode("NER", "NER004", logname="test") == (
                "NER.004",
                True,
            )
            assert adminone.get_pcode("ABC", "NER004", logname="test") == (
                None,
                True,
            )

            admintwo = AdminLevel(config, admin_level=2, retriever=retriever)
            admintwo.setup_from_url(admin_url=url)
            admintwo.load_legacy_pcodes(legacy_url=legacy_url)
            assert admintwo.pcode_to_parent["YEM.020.001"] == "YEM.020"
            assert admintwo.get_pcode("YEM", "YE03001", logname="test") == (
                None,
                True,
            )

            admintwo.load_legacy_pcode_formats(legacy_formats_url=formats_url)
            assert admintwo.get_pcode("YEM", "YE3001", logname="test") == (
                "YEM.020.001",
                True,
            )
            assert admintwo.get_pcode("YEM", "YEM3001", logname="test") == (
                "YEM.020.001",
                True,
            )
            assert admintwo.get_pcode(
                "YEM", "YEM3001", parent="Blah", logname="test"
            ) == (
                "YEM.020.001",
                True,
            )
            assert admintwo.get_pcode("YEM", "YEM03001", logname="test") == (
                "YEM.020.001",
                True,
            )
            assert admintwo.get_pcode("YEM", "YE301", logname="test") == (
                "YEM.020.001",
                True,
            )
            assert admintwo.get_pcode("YEM", "YEM30001", logname="test") == (
                "YEM.020.001",
                True,
            )
            assert admintwo.get_pcode("YEM", "YEM030001", logname="test") == (
                "YEM.020.001",
                True,
            )
            assert admintwo.get_pcode("NGA", "NG015001", logname="test") == (
                "NGA.015.001",
                True,
            )
            assert admintwo.get_pcode("NGA", "NG15001", logname="test") == (
                "NGA.015.001",
                True,
            )
            assert admintwo.get_pcode("NGA", "NGA015001", logname="test") == (
                "NGA.015.001",
                True,
            )
            assert admintwo.get_pcode("NGA", "NG1501", logname="test") == (
                "NGA.015.001",
                True,
            )
            assert admintwo.get_pcode("NGA", "NG3614", logname="test") == (
                "NGA.036.014",
                True,
            )
            # Algorithm inserts 0 to make NG001501 and hence fails (NG001 is in any
            # case a valid admin 1)
            assert admintwo.get_pcode("NGA", "NG01501", logname="test") == (
                None,
                True,
            )
            # Algorithm can only insert one zero per admin level right now
            assert admintwo.get_pcode("NGA", "NG0151", logname="test") == (
                None,
                True,
            )
            assert admintwo.get_pcode("NGA", "NG151", logname="test") == (
                None,
                True,
            )
            assert admintwo.get_pcode("NER", "NER004009", logname="test") == (
                "NER.004.009",
                True,
            )
            assert admintwo.get_pcode("NER", "NE04009", logname="test") == (
                "NER.004.009",
                True,
            )
            # Algorithm inserts 0 to make NER000409 and hence fails (it has no
            # knowledge that NER000 is an invalid admin 1)
            assert admintwo.get_pcode("NER", "NE00409", logname="test") == (
                None,
                True,
            )

            assert admintwo.get_pcode("DZA", "DZ009009", logname="test") == (
                "DZA.028.008",
                True,
            )
            assert admintwo.get_pcode("DZA", "DZ0090009", logname="test") == (
                "DZA.028.008",
                True,
            )

            assert admintwo.get_pcode("COL", "CO08849", logname="test") == (
                "COL.002.023",
                True,
            )
            # Algorithm removes 0 to make CO80849 and hence fails (it has no
            # knowledge that CO80 is an invalid admin 1)
            assert admintwo.get_pcode("COL", "CO080849", logname="test") == (
                None,
                True,
            )
            assert admintwo.get_pcode(
                "NER", "NE00409", parent="blah", logname="test"
            ) == (
                None,
                True,
            )

            admintwo.set_parent_admins_from_adminlevels([adminone])
            # The lookup in admin1 reveals that adding a 0 prefix to the admin1
            # is not a valid admin1 (NER000) so the algorithm tries adding
            # the 0 prefix at the admin2 level instead and hence succeeds
            assert admintwo.get_pcode("NER", "NE00409", logname="test") == (
                "NER.004.009",
                True,
            )
            # we don't use the parent because it could have a pcode length issue
            # itself
            assert admintwo.get_pcode(
                "NER", "NE00409", parent="blah", logname="test"
            ) == (
                "NER.004.009",
                True,
            )
            # The lookup in admin1 reveals that removing the 0 prefix from the
            # admin1 is not a valid admin1 (CO80849) so the algorithm tries
            # removing the 0 prefix at the admin2 level instead and hence succeeds
            assert admintwo.get_pcode("COL", "CO080849", logname="test") == (
                "COL.002.023",
                True,
            )

            # a parent with no legacy p-codes loaded still disambiguates using
            # the Legacy P-Code column of its current data
            parent = AdminLevel(config, retriever=retriever)
            parent.setup_from_url(admin_url=url)
            admintwo.set_parent_admins_from_adminlevels([parent])
            assert admintwo.get_pcode("COL", "CO080849", logname="test") == (
                "COL.002.023",
                True,
            )

    def test_adminlevel_new_pcodes(
        self, caplog, config, url, legacy_url, formats_url, fixtures_dir
    ):
        with (
            temp_dir(
                "TestAdminLevelPCodeFormats",
                delete_on_success=True,
                delete_on_failure=False,
            ) as tempdir,
            Download(user_agent="test") as downloader,
        ):
            retriever = Retrieve(
                downloader,
                tempdir,
                fixtures_dir,
                tempdir,
                save=False,
                use_saved=True,
            )
            adminone = AdminLevel(config, retriever=retriever)
            adminone.setup_from_url(admin_url=url)
            adminone.load_legacy_pcodes(legacy_url=legacy_url)
            adminone.load_legacy_pcode_formats(legacy_formats_url=formats_url)
            assert adminone.convert_admin_pcode_length("YEM", "YEME123") is None
            # new p-codes, dotted or not
            assert adminone.get_pcode("YEM", "YEM.020") == ("YEM.020", True)
            assert adminone.get_pcode("YEM", "yem.020") == ("YEM.020", True)
            # a p-code of another country is not a match
            assert adminone.get_pcode("AFG", "YEM.020") == (None, True)
            # undotted new p-codes are read structurally only without legacy p-codes
            newonly = AdminLevel(config, retriever=retriever)
            newonly.setup_from_url(admin_url=url)
            assert newonly.get_pcode("YEM", "YEM020") == ("YEM.020", True)
            # with legacy p-codes loaded this could also be YE20 (YEM.010)
            assert adminone.get_pcode("YEM", "YEM020") == (None, True)
            assert adminone.get_pcode("YEM", "YEM.999") == (None, True)
            # length repair needs only formats, using the Legacy P-Code column
            formatsonly = AdminLevel(config, retriever=retriever)
            formatsonly.setup_from_url(admin_url=url)
            formatsonly.load_legacy_pcode_formats(legacy_formats_url=formats_url)
            # including different zero padding and country code
            for adminlevel in (formatsonly, adminone):
                for name in ("YE30", "YEM30", "YEM030", "ye30"):
                    assert adminlevel.get_pcode("YEM", name) == ("YEM.020", True)
            assert adminone.get_pcode("NGA", "NG15", logname="test") == (
                "NGA.015",
                True,
            )
            assert adminone.get_pcode("NER", "NER004") == ("NER.004", True)
            assert adminone.get_pcode("ABC", "NER004") == (None, True)
            # a legacy mapping value resolves to the new p-code and an unknown
            # one is ignored instead of raising KeyError
            mapped = AdminLevel(
                {
                    "admin_name_mappings": {
                        "YEM|Dali": "YE30",
                        "YEM|Nowhere": "YE99",
                    }
                },
                retriever=retriever,
            )
            mapped.setup_from_url(admin_url=url)
            assert mapped.output_admin_name_mappings() == [
                "YEM|Dali: Ad Dali' (YEM.020) from legacy YE30",
                "YEM|Nowhere: YE99 is not a known p-code so is ignored!",
            ]
            assert mapped.get_pcode("YEM", "Dali") == ("YEM.020", True)
            assert mapped.get_pcode("YEM", "Nowhere", fuzzy_match=False) == (
                None,
                True,
            )

            admintwo = AdminLevel(config, admin_level=2, retriever=retriever)
            admintwo.setup_from_url(admin_url=url)
            admintwo.load_legacy_pcodes(legacy_url=legacy_url)
            admintwo.load_legacy_pcode_formats(legacy_formats_url=formats_url)
            assert admintwo.pcode_to_parent["YEM.020.001"] == "YEM.020"
            assert admintwo.get_pcode("NGA", "NGA.015.001") == ("NGA.015.001", True)
            assert admintwo.get_pcode("NGA", "NGA015001") == ("NGA.015.001", True)
            assert admintwo.get_pcode("NGA", "NG015001") == ("NGA.015.001", True)
            # structural normalisation of new codes
            assert admintwo.get_pcode("NGA", "NGA.15.1") == ("NGA.015.001", True)
            assert admintwo.get_pcode("NGA", "nga015001") == ("NGA.015.001", True)
            assert admintwo.get_pcode("NGA", "NGA.015.999") == (None, True)
            assert admintwo.get_pcode("NGA", "NGA.015.001.001") == (None, True)
            assert admintwo.get_pcode("NGA", "NGA01500") == (None, True)
            # exact legacy code wins over the structural reading of the same string
            assert admintwo.get_pcode("MMR", "MMR015006") == ("MMR.015.004", True)
            assert admintwo.convert_admin_pcode_length("MMR", "MMR015006") == (
                "MMR.015.004"
            )
            assert admintwo.get_pcode("MMR", "MMR.015.006") == ("MMR.015.006", True)
            # COL005001 is COL.005.001 without dots or legacy CO05001 with a
            # different country code, so only the parent can decide
            caplog.clear()
            assert admintwo.get_ambiguous_pcodes("COL", "COL005001") == (
                "COL.001.001",
                "COL.005.001",
            )
            for pcode in ("CO05001", "COL.005.001", "COL001001", "COL999999"):
                assert admintwo.get_ambiguous_pcodes("COL", pcode) is None
            # only a final lookup logs
            assert admintwo.convert_admin_pcode_length("COL", "COL005001") is None
            assert caplog.records == []
            for _ in range(2):
                assert admintwo.get_pcode("COL", "COL005001") == (None, True)
            assert [record.getMessage() for record in caplog.records] == [
                "COL: Ambiguous p-code COL005001 could be COL.001.001 (legacy) or COL.005.001 (new), not matched!"
            ]
            for parent, expected in (
                ("COL.005", "COL.005.001"),
                ("COL.001", "COL.001.001"),
                ("COL.002", None),
            ):
                assert admintwo.get_pcode("COL", "COL005001", parent=parent) == (
                    expected,
                    True,
                )
            assert admintwo.get_pcode("COL", "CO05001") == ("COL.001.001", True)
            assert admintwo.get_pcode("COL", "COL.005.001") == ("COL.005.001", True)
            # both readings (AFG.021.010 and AFG.021.011) have the same parent
            assert admintwo.get_pcode("AFG", "AFG021011", parent="AFG.021") == (
                None,
                True,
            )
            # a legacy code missing from the Legacy P-Code column cannot be translated
            assert "EG0119" in admintwo.legacy_pcodes
            assert admintwo.get_pcode("EGY", "EG0119") == (None, True)
            # nor is it read as a new p-code: MA002003 is Mediouna, MAR.002.003 is not
            caplog.clear()
            assert admintwo.get_pcode("MAR", "MAR002003") == (None, True)
            assert [record.getMessage() for record in caplog.records] == [
                "MAR: Ambiguous p-code MAR002003 could be MA002003 (legacy without a unique current p-code) or MAR.002.003 (new), not matched!"
            ]
            assert admintwo.get_pcode("MAR", "MAR.002.003") == ("MAR.002.003", True)
            # unless it is under the parent supplied
            assert admintwo.get_pcode("MAR", "MAR002003", parent="MAR.002") == (
                "MAR.002.003",
                True,
            )
            for parent in ("MAR.004", "MAR"):
                assert admintwo.get_pcode("MAR", "MAR002003", parent=parent) == (
                    None,
                    True,
                )
            # the country is repaired even if there is no legacy admin 2 length
            assert admintwo.get_pcode("KGZ", "KGZ02205000000") == ("KGZ.001.001", True)
            assert admintwo.get_pcode("DZA", "DZ009009") == ("DZA.028.008", True)
            assert admintwo.get_pcode("YEM", "YE3001") == ("YEM.020.001", True)

            # legacy codes that are blank, placeholders or ambiguous are not mapped
            adminone.setup_from_iterable(
                [
                    self.pcode_row("XYZ", "1", "XYZ.001", "XY1"),
                    self.pcode_row("XYZ", "1", "XYZ.002", "XY1"),
                    self.pcode_row("XYZ", "1", "XYZ.003", "1_11"),
                    self.pcode_row("XYZ", "1", "XYZ.004", ""),
                ]
            )
            assert adminone.get_pcode_from_legacy("XYZ", "XY1") is None
            assert "XY1" not in adminone.legacy_to_pcode["XYZ"]
            assert adminone.get_pcode_from_legacy("XYZ", "1_11") is None
            assert adminone.get_pcode("XYZ", "XY1", fuzzy_match=False) == (None, True)

    @staticmethod
    def pcode_row(countryiso3, level, pcode, legacy_pcode, parent=""):
        return {
            "Location": countryiso3,
            "Admin Level": level,
            "P-Code": pcode,
            "Legacy P-Code": legacy_pcode,
            "Name": pcode,
            "Parent P-Code": parent,
        }

    @staticmethod
    def format_row(countryiso3, *lengths):
        lengths = [*lengths, "", "", ""]
        return {
            "Location": countryiso3,
            "Country Length": lengths[0],
            "Admin 1 Length": lengths[1],
            "Admin 2 Length": lengths[2],
            "Admin 3 Length": lengths[3],
        }

    def test_untranslatable_legacy_pcode_not_read_as_new(self):
        adminone = AdminLevel()
        adminone.setup_from_iterable(
            [
                self.pcode_row("DZA", "1", "DZA.001", "", "DZA"),
                self.pcode_row("DZA", "1", "DZA.002", "DZ002"),
            ]
        )
        # DZ001 is not known to be a legacy p-code
        assert adminone.get_pcode("DZA", "DZA001") == ("DZA.001", True)
        adminone.load_legacy_pcodes_from_iterable(
            [
                {"Location": "DZA", "Admin Level": "1", "P-Code": pcode}
                for pcode in ("DZ001", "DZ002")
            ]
        )
        adminone.load_legacy_pcode_formats_from_iterable(
            [self.format_row("DZA", "2", "3")]
        )
        assert adminone.get_pcode("DZA", "DZA001") == (None, True)
        # the country as parent does not decide
        assert adminone.get_pcode("DZA", "DZA001", parent="DZA") == (None, True)
        assert adminone.get_ambiguous_pcodes("DZA", "DZA001") is None
        for pcode in ("DZA001", "DZ001", "dz001"):
            assert adminone.get_untranslatable_legacy_pcode("DZA", pcode) == "DZ001"
        # translatable, current, unknown and not a p-code
        for pcode in ("DZA002", "DZ002", "DZA.001", "DZ099", "Adrar", ""):
            assert adminone.get_untranslatable_legacy_pcode("DZA", pcode) is None
        assert adminone.get_pcode("DZA", "DZA.001") == ("DZA.001", True)
        assert adminone.get_pcode("DZA", "DZA002") == ("DZA.002", True)

    def test_shared_legacy_pcode_not_read_as_new(self):
        adminone = AdminLevel()
        adminone.setup_from_iterable(
            [
                self.pcode_row("MMR", "1", "MMR.001", "MMR003"),
                self.pcode_row("MMR", "1", "MMR.002", "MMR003"),
                self.pcode_row("MMR", "1", "MMR.003", ""),
            ]
        )
        assert adminone.get_pcode("MMR", "MMR003") == (None, True)
        assert adminone.get_untranslatable_legacy_pcode("MMR", "MMR003") == "MMR003"
        assert adminone.get_pcode("MMR", "MMR.003") == ("MMR.003", True)

    def test_numeric_legacy_pcode_ignored(self):
        adminone = AdminLevel()
        adminone.setup_from_iterable([self.pcode_row("ABW", "1", "ABW.001", 1)])
        assert adminone.get_pcode_list() == ["ABW.001"]
        assert adminone.legacy_pcodes == []

    def test_legacy_pcode_with_letters(self):
        admintwo = AdminLevel(admin_level=2)
        admintwo.setup_from_iterable(
            [
                self.pcode_row("IRQ", "2", "IRQ.008.002", "IQG08Q02", "IRQ.008"),
                self.pcode_row("MMR", "2", "MMR.015.008", "MMR015S002", "MMR.015"),
            ]
        )
        for countryiso3, legacy_pcode, pcode in (
            ("IRQ", "IQG08Q02", "IRQ.008.002"),
            ("MMR", "MMR015S002", "MMR.015.008"),
        ):
            assert AdminLevel.looks_like_pcode(legacy_pcode)
            assert admintwo.get_pcode_from_legacy(countryiso3, legacy_pcode) == pcode
            assert admintwo.convert_admin_pcode_length(countryiso3, legacy_pcode) == (
                pcode
            )
            assert admintwo.get_pcode(countryiso3, legacy_pcode) == (pcode, True)
        for string in ("Baghdad", "1_11", "1", "IQG", "IQG08 Q02"):
            assert not AdminLevel.looks_like_pcode(string)

    def test_legacy_repair_with_parent_without_legacy_pcodes(self):
        adminone = AdminLevel()
        adminone.setup_from_iterable([self.pcode_row("DZA", "1", "DZA.044", "")])
        admintwo = AdminLevel(admin_level=2)
        admintwo.setup_from_iterable(
            [self.pcode_row("DZA", "2", "DZA.044.001", "DZ010001", "DZA.044")]
        )
        admintwo.load_legacy_pcode_formats_from_iterable(
            [self.format_row("DZA", "2", "3", "3")]
        )
        admintwo.set_parent_admins_from_adminlevels([adminone])
        assert admintwo.get_pcode("DZA", "DZ10001") == ("DZA.044.001", True)

    def test_new_pcode_regex_no_backtracking(self, config):
        adminone = AdminLevel(config)
        assert adminone.convert_new_pcode("AFG", "AFG" + "1" * 60 + "x") is None

    def test_load_legacy_pcodes_idempotent(self, config):
        adminone = AdminLevel(config)
        rows = [{"Location": "AFG", "Admin Level": "1", "P-Code": "AF01"}]
        adminone.load_legacy_pcodes_from_iterable(rows)
        adminone.load_legacy_pcodes_from_iterable(rows)
        assert adminone.legacy_pcodes == ["AF01"]

    def test_load_legacy_pcode_formats_resets_repair_index(self, config):
        adminone = AdminLevel(config)
        adminone._get_repair_index()
        assert adminone._repair_index is not None
        adminone.load_legacy_pcode_formats_from_iterable(
            [self.format_row("AFG", "2", "2")]
        )
        assert adminone._repair_index is None

    def test_get_parent_pcodes_per_country(self, config):
        parent = AdminLevel(config)
        # current p-codes for AFG and NER, legacy p-codes for AFG only
        parent.pcode_to_iso3 = {"AFG.1": "AFG", "NER.1": "NER", "NER.2": "NER"}
        parent.load_legacy_pcodes_from_iterable(
            [{"Location": "AFG", "Admin Level": "1", "P-Code": "AF01"}]
        )
        child = AdminLevel(config)
        child.set_parent_admins_from_adminlevels([parent])
        # legacy p-codes for the country take precedence
        assert child._get_parent_pcodes(0, "AFG") == {"AF01"}
        # no legacy p-codes for NER: no check as current p-codes cannot match
        assert child._get_parent_pcodes(0, "NER") is None
        # no p-codes at all for the country, or no such parent: no check
        assert child._get_parent_pcodes(0, "COL") is None
        assert child._get_parent_pcodes(1, "AFG") is None

    def test_pcode_length_several_readings(self):
        rows = [
            {
                "Location": "ARM",
                "Admin Level": level,
                "P-Code": pcode,
                "Legacy P-Code": legacy_pcode,
                "Name": name,
                "Parent P-Code": parent,
            }
            for level, pcode, legacy_pcode, name, parent in (
                ("1", "ARM.001", "AM01", "Yerevan", "ARM"),
                ("1", "ARM.002", "AM02", "Aragatsotn", "ARM"),
                ("1", "ARM.010", "AM10", "Vayots Dzor", "ARM"),
                ("2", "ARM.001.001", "AM011", "Yerevan", "ARM.001"),
                ("2", "ARM.002.001", "AM021", "Ashtarak", "ARM.002"),
                ("2", "ARM.010.001", "AM101", "Yeghegnadzor", "ARM.010"),
                ("2", "ARM.010.002", "AM102", "Vayk", "ARM.010"),
            )
        ]
        formats = [
            {
                "Location": "ARM",
                "Country Length": "2",
                "Admin 1 Length": "2",
                "Admin 2 Length": "1",
                "Admin 3 Length": "",
            }
        ]
        adminone = AdminLevel(admin_level=1)
        adminone.setup_from_iterable(rows)
        admintwo = AdminLevel(admin_level=2)
        admintwo.setup_from_iterable(rows)
        for admin in (adminone, admintwo):
            admin.load_legacy_pcode_formats_from_iterable(formats)
        admintwo.set_parent_admins_from_adminlevels([adminone])
        # AM011 (01, 01) or AM101 (010, 1)
        assert admintwo.convert_admin_pcode_length("ARM", "AM0101") is None
        # Only one reading is a known p-code
        assert admintwo.convert_admin_pcode_length("ARM", "AM0201") == "ARM.002.001"
        assert admintwo.convert_admin_pcode_length("ARM", "AM1001") == "ARM.010.001"
