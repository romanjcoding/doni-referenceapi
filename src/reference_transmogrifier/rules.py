"""The rules that turn raw hardware values into reference-repository values.

They use only the standard library. The generator applies them through its
pydantic models, and a tool that runs on a node, such as cc-checks, can import
this module without the generator's dependencies.

A function returns None for a value it doesn't know. The models decide whether
that is an error.
"""

import datetime
import re

# Canonical maker names, by the full name in lower case, else by its first word.
MANUFACTURERS_BY_FULL_NAME = {
    "advanced micro devices, inc. [amd/ati]": "AMD",
    "sk hynix": "SK Hynix",
    "kioxia corporation": "Kioxia",
    "american megatrends international, llc.": "AMI",
    "advanced micro devices, inc.": "AMD",
}
# Only these names go by their first word. "advanced" is too common to mean AMD.
MANUFACTURERS_BY_FIRST_WORD = {
    "altera": "Altera",
    "ami": "AMI",
    "broadcom": "Broadcom",
    "cavium": "Cavium",
    "dell": "Dell",
    "fujitsu": "Fujitsu",
    "gigabyte": "Gigabyte",
    "amd": "AMD",
    "authenticamd": "AMD",  # /proc/cpuinfo's name, which is all a user without root has
    "intel": "Intel",
    "genuineintel": "Intel",
    "kioxia": "Kioxia",
    "matrox": "Matrox",
    "micron": "Micron",
    "mellanox": "Mellanox",
    "nvidia": "NVIDIA",
    "phison": "Phison",
    "quanta": "Quanta",
    "samsung": "Samsung",
    "seagate": "Seagate",
    "toshiba": "Toshiba",
    "qlogic": "QLogic",
    "sk": "SK Hynix",
    "hynix": "SK Hynix",
    "skhynix": "SK Hynix",
    "xilinx": "Xilinx",
    "sandisk": "Sandisk",
}

# Every chassis name a record can have.
CHASSIS_MODELS = {
    "PowerEdge C4130",
    "PowerEdge C4140",
    "PowerEdge FC430",
    "PowerEdge FX700",
    "PowerEdge R630",
    "PowerEdge R650",
    "PowerEdge R730",
    "PowerEdge R740",
    "PowerEdge R740xd",
    "PowerEdge R740xa",
    "PowerEdge R750",
    "PowerEdge R750xa",
    "PowerEdge R6525",
    "PowerEdge R7525",
    "PowerEdge R840",
    "PowerEdge XE8545",
    "PowerEdge XE9640",
    "R181-T92-00",
    "AS-3015MR-H10TNR",
    "QuantaGrid S74G-2U 1S7G2000026",
}
# Product names that the firmware spells differently.
CHASSIS_ALIASES = {
    "FX700": "PowerEdge FX700",
    "AS -3015MR-H10TNR": "AS-3015MR-H10TNR",
}

# Display-class PCI devices that are not GPUs, as (vendor_id, device_id).
NON_GPU_DISPLAY_PCI_IDS = {
    ("102b", "0534"),  # Matrox G200eR2 (BMC)
    ("102b", "0536"),  # Matrox G200eW3 (BMC)
    ("1a03", "2000"),  # ASPEED Graphics Family (BMC)
    ("1002", "13c0"),  # AMD Zen 5 integrated graphics
}
# GPU model names that replace a misleading pci.ids name, by (vendor_id, device_id).
GPU_MODEL_NAMES = {
    # pci.ids: "GH100 [GH200 120GB / 480GB]". Those sizes match the Grace CPU's
    # LPDDR5X options. The GPU has 96GB of HBM3, and the 144GB HBM3e part has
    # its own ID, 10de:2348.
    ("10de", "2342"): "GH200 96GB HBM3",
}
# FPGAs that are not in PCI class 12 (processing accelerator), as (vendor_id, device_id, class).
FPGA_PCI_IDS = {("10ee", "903f", "028000")}  # Xilinx Alveo U280
# FPGA model names that upstream pci.ids lacks. Our copy of it has them added by hand.
FPGA_MODEL_NAMES = {
    ("10ee", "903f"): "Alveo U280",
    ("1172", "2494"): "Arria 10 GX 1150",
}

# Whole disks: no partitions, md RAID, pmem or loop devices.
DISK_NAME = re.compile(r"^(nvme\d+n\d+|sd[a-z]+)$")

HZ_UNITS = {"hz": 1, "khz": 10**3, "mhz": 10**6, "ghz": 10**9}
BYTE_UNITS = {
    "b": 1,
    "kb": 10**3,
    "mb": 10**6,
    "gb": 10**9,
    "tb": 10**12,
    "kib": 2**10,
    "mib": 2**20,
    "gib": 2**30,
    "tib": 2**40,
}


def manufacturer(name):
    """A maker's canonical name: "Intel Corporation" -> "Intel"."""
    name = (name or "").strip().lower()
    return MANUFACTURERS_BY_FULL_NAME.get(name) or MANUFACTURERS_BY_FIRST_WORD.get(
        name.split(" ")[0]
    )


def chassis_model(product_name):
    """The canonical chassis name for the firmware's product name."""
    if product_name in CHASSIS_MODELS:
        return product_name  # some canonical names have a "(" too
    # lshw can append a SKU: "PowerEdge R630 (SKU=NotProvided;ModelName=PowerEdge R630)"
    name = (product_name or "").split("(")[0].strip()
    return CHASSIS_ALIASES.get(name) or (name if name in CHASSIS_MODELS else None)


def bios_date(text):
    """A BIOS date as a datetime.date."""
    if not text:
        return None
    # "005/17/2018" occurs too
    without_zeros = text.strip().lower().lstrip("0")
    for value, pattern in (
        (text, "%Y-%m-%d"),  # 2023-12-12
        (without_zeros, "%m/%d/%Y"),  # 05/17/2018
        (without_zeros, "%b %d %Y"),  # Jan 13 2022
    ):
        try:
            return datetime.datetime.strptime(value, pattern).date()
        except ValueError:
            pass
    return None


def _amount(text, units):
    """A number with a unit, such as "2.6 GHz", in the base unit."""
    found = re.match(r"^([\d.]+)\s*([a-z]+)$", str(text or "").strip().lower())
    if not found or found.group(2) not in units:
        return None
    return int(float(found.group(1)) * units[found.group(2)])


def speed_hz(text):
    """A clock speed from DMI in Hz: "2600 MHz" -> 2600000000."""
    return _amount(text, HZ_UNITS)


def size_bytes(text):
    """A size in bytes: "3.8 MiB" -> 3984588."""
    return _amount(text, BYTE_UNITS)


def cache_per_instance(text):
    """The size of one cache, from lscpu's rounded total: "3.8 MiB (80 instances)" -> 49807."""
    found = re.match(r"^\s*(.+?)\s*\((\d+) instances?\)", str(text or ""))
    total = size_bytes(found.group(1)) if found else None
    return None if total is None else total // int(found.group(2))


def record_mac(mac):
    """A MAC in lower case. An InfiniBand address is cut to its last 8 octets."""
    return ":".join(str(mac or "").strip().lower().split(":")[-8:])


def disk_interface(vendor, by_path):
    """A disk's interface, guessed from its name under /dev/disk/by-path."""
    if vendor == "NVMe":
        return "PCIe"  # an NVMe drive behind a SCSI HBA
    for marker, interface in (
        ("scsi", "SAS"),
        ("sas", "SAS"),
        ("nvme", "PCIe"),
        ("ata", "SATA"),
    ):
        if marker in (by_path or ""):
            return interface
    return None


def disk_vendor(vendor):
    """The vendor, unless the disk reports its protocol ("ATA", "NVMe") instead."""
    return None if not vendor or vendor in ("ATA", "NVMe") else vendor


def is_gpu(vendor_id, device_id, pci_class):
    """Whether a PCI device is a GPU: display class, but not BMC or integrated graphics."""
    return (
        pci_class.startswith("03")
        and (vendor_id, device_id) not in NON_GPU_DISPLAY_PCI_IDS
    )


def is_fpga(vendor_id, device_id, pci_class):
    """Whether a PCI device is an FPGA."""
    return (
        pci_class.startswith("12") or (vendor_id, device_id, pci_class) in FPGA_PCI_IDS
    )


def gpu(devices):
    """The gpu section, from (vendor_id, device_id, vendor name, pci.ids name) of each GPU.

    GPUs with the same PCI ID share one entry in "devices", sorted by model.
    """
    if not devices:
        return {"gpu": False}
    by_id = {}
    for vendor_id, device_id, vendor, name in devices:
        entry = by_id.setdefault(
            (vendor_id, device_id),
            {
                "model": GPU_MODEL_NAMES.get((vendor_id, device_id), name),
                "vendor": manufacturer(vendor) or vendor,
                "count": 0,
            },
        )
        entry["count"] += 1
    entries = sorted(by_id.values(), key=lambda entry: entry["model"] or "")
    return {
        "gpu": True,
        "gpu_count": len(devices),
        # Deprecated in favor of "devices": every model, and every vendor once.
        "gpu_model": ", ".join(e["model"] for e in entries if e["model"]) or None,
        "gpu_vendor": ", ".join(sorted({e["vendor"] for e in entries if e["vendor"]}))
        or None,
        "devices": entries,
    }


def fpga(devices):
    """The fpga section, from the same details of each FPGA. A record holds only the first."""
    if not devices:
        return None
    vendor_id, device_id, vendor, name = devices[0]
    return {
        "board_model": FPGA_MODEL_NAMES.get((vendor_id, device_id), name),
        "board_vendor": manufacturer(vendor) or vendor,
    }
