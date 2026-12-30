import datetime
import pathlib
import subprocess
import sys

from oslotest import base

from reference_transmogrifier import rules
from reference_transmogrifier.models import reference_repo


class TestNames(base.BaseTestCase):
    def test_manufacturer(self):
        for raw, expected in (
            ("Intel Corporation", "Intel"),
            ("Dell Inc.", "Dell"),
            ("SEAGATE", "Seagate"),
            ("SK hynix", "SK Hynix"),
            ("Advanced Micro Devices, Inc. [AMD/ATI]", "AMD"),
            ("GenuineIntel", "Intel"),
            ("AuthenticAMD", "AMD"),
            ("Advanced Something Else", None),
            ("Supermicro", None),
            ("", None),
            (None, None),
        ):
            self.assertEqual(expected, rules.manufacturer(raw), raw)

    def test_chassis_model(self):
        for raw, expected in (
            ("PowerEdge R630", "PowerEdge R630"),
            (
                "PowerEdge R630 (SKU=NotProvided;ModelName=PowerEdge R630)",
                "PowerEdge R630",
            ),
            ("FX700", "PowerEdge FX700"),
            ("AS -3015MR-H10TNR (To be filled by O.E.M.)", "AS-3015MR-H10TNR"),
            ("Some New Box", None),
            (None, None),
        ):
            self.assertEqual(expected, rules.chassis_model(raw), raw)

    def test_rules_and_models_know_the_same_names(self):
        makers = set(rules.MANUFACTURERS_BY_FULL_NAME.values())
        makers |= set(rules.MANUFACTURERS_BY_FIRST_WORD.values())
        self.assertEqual({m.value for m in reference_repo.ManufacturerEnum}, makers)
        self.assertEqual(
            {m.value for m in reference_repo.ChassisModelEnum}, rules.CHASSIS_MODELS
        )


class TestValues(base.BaseTestCase):
    def test_bios_date(self):
        for raw, expected in (
            ("2023-12-12", datetime.date(2023, 12, 12)),
            ("05/17/2018", datetime.date(2018, 5, 17)),
            ("005/17/2018", datetime.date(2018, 5, 17)),
            ("Jan 13 2022", datetime.date(2022, 1, 13)),
            ("13/45/2020", None),
            ("", None),
            (None, None),
        ):
            self.assertEqual(expected, rules.bios_date(raw), raw)

    def test_numbers_with_units(self):
        self.assertEqual(2600000000, rules.speed_hz("2600 MHz"))
        self.assertEqual(2450000000, rules.speed_hz("2.45 GHz"))
        self.assertIsNone(rules.speed_hz("Unknown"))
        self.assertEqual(3984588, rules.size_bytes("3.8 MiB"))
        self.assertEqual(480 * 10**9, rules.size_bytes("480GB"))
        self.assertIsNone(rules.size_bytes(None))

    def test_cache_per_instance(self):
        # Ice Lake has 48 KiB per core, but lscpu rounds the total before we divide it.
        self.assertEqual(49807, rules.cache_per_instance("3.8 MiB (80 instances)"))
        self.assertEqual(504 * 2**20, rules.cache_per_instance("504 MiB (1 instance)"))
        self.assertIsNone(rules.cache_per_instance("32 KiB"))
        self.assertIsNone(rules.cache_per_instance(None))

    def test_record_mac(self):
        self.assertEqual("b8:ce:f6:44:02:87", rules.record_mac("B8:CE:F6:44:02:87"))
        infiniband = "00:00:10:49:fe:80:00:00:00:00:00:00:b8:59:9f:03:00:1c:8a:b4"
        self.assertEqual("b8:59:9f:03:00:1c:8a:b4", rules.record_mac(infiniband))

    def test_disks(self):
        by_path = "/dev/disk/by-path/pci-0000:18:00.0-%s"
        self.assertEqual("SAS", rules.disk_interface("ATA", by_path % "scsi-0:2:0:0"))
        self.assertEqual("PCIe", rules.disk_interface("NVMe", by_path % "scsi-0:2:0:0"))
        self.assertEqual("PCIe", rules.disk_interface(None, by_path % "nvme-1"))
        self.assertEqual("SATA", rules.disk_interface("ATA", by_path % "ata-1"))
        self.assertIsNone(rules.disk_interface(None, None))
        self.assertIsNone(rules.disk_vendor("ATA"))
        self.assertEqual("SEAGATE", rules.disk_vendor("SEAGATE"))
        self.assertTrue(rules.DISK_NAME.match("nvme0n1"))
        self.assertFalse(rules.DISK_NAME.match("nvme0n1p1"))


class TestPciDevices(base.BaseTestCase):
    def test_what_counts(self):
        self.assertTrue(rules.is_gpu("10de", "1e30", "030200"))
        self.assertFalse(rules.is_gpu("102b", "0536", "030000"))  # BMC video
        self.assertFalse(rules.is_gpu("1002", "13c0", "030000"))  # integrated graphics
        self.assertFalse(rules.is_gpu("8086", "1572", "020000"))
        # The U280 calls itself a network controller.
        self.assertTrue(rules.is_fpga("10ee", "903f", "028000"))
        self.assertTrue(rules.is_fpga("1172", "2494", "120000"))
        self.assertFalse(rules.is_fpga("8086", "1572", "028000"))

    def test_gpu(self):
        self.assertEqual({"gpu": False}, rules.gpu([]))
        p100 = ("10de", "15f8", "NVIDIA Corporation", "GP100GL [Tesla P100 PCIe 16GB]")
        v100 = ("10de", "1db6", "NVIDIA Corporation", "GV100GL [Tesla V100 PCIe 32GB]")
        section = rules.gpu([v100, p100, p100])
        self.assertEqual((3, "NVIDIA"), (section["gpu_count"], section["gpu_vendor"]))
        self.assertEqual(f"{p100[3]}, {v100[3]}", section["gpu_model"])
        self.assertEqual(
            [
                {"model": p100[3], "vendor": "NVIDIA", "count": 2},
                {"model": v100[3], "vendor": "NVIDIA", "count": 1},
            ],
            section["devices"],
        )
        gh200 = ("10de", "2342", "NVIDIA Corporation", "GH100 [GH200 120GB / 480GB]")
        self.assertEqual("GH200 96GB HBM3", rules.gpu([gh200])["gpu_model"])

    def test_fpga(self):
        self.assertIsNone(rules.fpga([]))
        # Without our own pci.ids, lspci has no name for this board.
        arria = ("1172", "2494", "Altera Corporation", "Device 2494")
        self.assertEqual(
            {"board_model": "Arria 10 GX 1150", "board_vendor": "Altera"},
            rules.fpga([arria]),
        )


class TestImport(base.BaseTestCase):
    def test_rules_need_only_the_standard_library(self):
        src = str(pathlib.Path(rules.__file__).parents[1])
        code = f"import sys; sys.path.insert(0, {src!r})\n"
        code += "import reference_transmogrifier.rules"
        # -I -S: no site-packages, so any other import fails.
        subprocess.run([sys.executable, "-I", "-S", "-c", code], check=True)
