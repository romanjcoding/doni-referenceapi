import datetime
from enum import Enum
from typing import Optional

from pydantic import UUID4, BaseModel, field_validator, computed_field, Field
from pydantic.functional_validators import BeforeValidator
from typing_extensions import Annotated, Self

from reference_transmogrifier import rules
from reference_transmogrifier.models import blazar, inspector


class NodeTypeEnum(str, Enum):
    arm_thunder = "arm_thunder"
    compute_zen5_grado = "compute_zen5_grado"
    compute_arm64 = "compute_arm64"
    compute_cascadelake = "compute_cascadelake"
    compute_cascadelake_r = "compute_cascadelake_r"
    compute_cascadelake_r_ib = "compute_cascadelake_r_ib"
    compute_gigaio = "compute_gigaio"
    compute_haswell = "compute_haswell"
    compute_haswell_ib = "compute_haswell_ib"
    compute_icelake_r650 = "compute_icelake_r650"
    compute_icelake_r750 = "compute_icelake_r750"
    compute_liqid = "compute_liqid"
    compute_nvdimm = "compute_nvdimm"
    compute_skylake = "compute_skylake"
    compute_zen3 = "compute_zen3"
    fpga = "fpga"
    gpu_a100_nvlink = "gpu_a100_nvlink"
    gpu_a100_pcie = "gpu_a100_pcie"
    gpu_gh200_96gb = "gpu_gh200_96gb"
    gpu_h100 = "gpu_h100"
    gpu_k80 = "gpu_k80"
    gpu_mi100 = "gpu_mi100"
    gpu_m40 = "gpu_m40"
    gpu_p100 = "gpu_p100"
    gpu_p100_nvlink = "gpu_p100_nvlink"
    gpu_p100_v100 = "gpu_p100_v100"
    gpu_rtx_6000 = "gpu_rtx_6000"
    gpu_v100 = "gpu_v100"
    gpu_v100_nvlink = "gpu_v100_nvlink"
    gpu_pontevecchio = "gpu_pontevecchio"
    storage = "storage"
    storage_hierarchy = "storage_hierarchy"
    storage_nvme = "storage_nvme"


class InstructionSetEnum(str, Enum):
    x86_64 = "x86_64"
    aarch64 = "aarch64"


class GpuAllocationEnum(str, Enum):
    pcie_passthrough = "pcie_passthrough"
    mig_slice = "mig_slice"
    full_node = "full_node"


class ManufacturerEnum(str, Enum):
    """Canonical representation for each manufacturer."""

    altera = "Altera"
    amd = "AMD"
    ami = "AMI"
    broadcom = "Broadcom"
    cavium = "Cavium"
    dell = "Dell"
    fujitsu = "Fujitsu"
    gigabyte = "Gigabyte"
    intel = "Intel"
    matrox = "Matrox"
    micron = "Micron"
    mellanox = "Mellanox"
    nvidia = "NVIDIA"
    phison = "Phison"
    quanta = "Quanta"
    samsung = "Samsung"
    seagate = "Seagate"
    toshiba = "Toshiba"
    qlogic = "QLogic"
    skhynix = "SK Hynix"
    xilinx = "Xilinx"
    sandisk = "Sandisk"
    kioxia = "Kioxia"


def normalize_manufacturer(name: str) -> ManufacturerEnum:
    """Coerce inputs to canonical representation."""
    canonical = rules.manufacturer(name)
    if canonical is None:
        raise ValueError(f"unknown manufacturer: {name!r}")
    return ManufacturerEnum(canonical)


# type alias to make calling it easy
NormalizedManufacturer = Annotated[
    ManufacturerEnum, BeforeValidator(normalize_manufacturer)
]


class Architecture(BaseModel):
    platform_type: InstructionSetEnum
    smp_size: int
    smt_size: int


class Bios(BaseModel):
    release_date: Optional[datetime.date] = None
    vendor: NormalizedManufacturer
    version: str

    @field_validator("release_date", mode="before")
    @classmethod
    def _convert_datestring(cls, v) -> datetime.date:
        return rules.bios_date(v)

    @field_validator("version", mode="before")
    @classmethod
    def _ensure_str(cls, v) -> str:
        if type(v) in [float]:
            return str(int(v))

        assert isinstance(v, str)
        return v


class ChassisModelEnum(str, Enum):
    dell_c4130 = "PowerEdge C4130"
    dell_c4140 = "PowerEdge C4140"
    dell_fc430 = "PowerEdge FC430"
    dell_fx700 = "PowerEdge FX700"
    dell_r630 = "PowerEdge R630"
    dell_r650 = "PowerEdge R650"
    dell_r730 = "PowerEdge R730"
    dell_r740 = "PowerEdge R740"
    dell_r740xd = "PowerEdge R740xd"
    dell_r740xa = "PowerEdge R740xa"
    dell_r750 = "PowerEdge R750"
    dell_r750xa = "PowerEdge R750xa"
    dell_r6525 = "PowerEdge R6525"
    dell_r7525 = "PowerEdge R7525"
    dell_r840 = "PowerEdge R840"
    dell_xe8545 = "PowerEdge XE8545"
    dell_xe9640 = "PowerEdge XE9640"
    gigabyte_r181_t92 = "R181-T92-00"
    supermicro_3015mr_h10tnr = "AS-3015MR-H10TNR"
    quanta_s74g_2u = "QuantaGrid S74G-2U 1S7G2000026"


class Chassis(BaseModel):
    manufacturer: Optional[NormalizedManufacturer] = None
    name: Optional[ChassisModelEnum] = None
    serial: Optional[str] = None

    @field_validator("manufacturer", mode="before")
    @classmethod
    def _get_manufacturer(cls, v):
        if not v or not isinstance(v, str) or v.strip() == "":
            return None
        try:
            return normalize_manufacturer(v)
        except Exception:
            return None

    @field_validator("name", mode="before")
    @classmethod
    def _get_model_name(cls, v) -> ChassisModelEnum:
        if not v or not isinstance(v, str):
            return None

        model = rules.chassis_model(v)
        if model is None:
            raise ValueError(f"unknown chassis: {v!r}")
        return ChassisModelEnum(model)


#
class MainMemory(BaseModel):
    ram_size: int

    @computed_field
    @property
    def humanized_ram_size(self) -> str:
        return f"{self.ram_size // 2**30} GiB"


class Monitoring(BaseModel):
    wattmeter: bool = False


class NetworkAdapter(BaseModel):
    bridged: bool = False
    device: Optional[str] = None
    driver: Optional[str] = None
    enabled: Optional[bool] = None
    interface: Optional[str] = None
    mac: str
    management: Optional[bool] = Field(default=False)
    model: Optional[str] = None
    mounted: Optional[bool] = Field(default=False)
    rate: Optional[int] = None
    vendor: Optional[NormalizedManufacturer] = None

    def __lt__(self: Self, other: Self):
        return self.mac < other.mac

    def __le__(self: Self, other: Self):
        return self.mac <= other.mac

    def __gt__(self: Self, other: Self):
        return self.mac > other.mac

    def __ge__(self: Self, other: Self):
        return self.mac >= other.mac


class Placement(BaseModel):
    node: Optional[str] = None
    rack: Optional[str] = None

    @field_validator("node", "rack", mode="before")
    @classmethod
    def _ensure_str(cls, v) -> str:
        if not v:
            return

        if isinstance(v, int):
            return str(v)

        assert isinstance(v, str)
        return v


class Processor(BaseModel):
    cache_l1d: Optional[int] = None
    cache_l1i: Optional[int] = None
    cache_l2: Optional[int] = None
    cache_l3: Optional[int] = None
    clock_speed: int
    instruction_set: str
    model: str
    vendor: NormalizedManufacturer
    version: Optional[str] = None

    @field_validator("clock_speed", mode="before")
    @classmethod
    def _convert_clockspeed(cls, v):
        if not v:
            return None
        return v


class StorageInterfaceEnum(str, Enum):
    sata = "SATA"
    sas = "SAS"
    pcie = "PCIe"
    # Nodes with this need to be fixed
    unknown = "UNKNOWN"


class StorageMediaTypeEnum(str, Enum):
    ssd = "SSD"
    rotational = "Rotational"


class StorageDevice(BaseModel):
    device: str
    interface: Optional[StorageInterfaceEnum] = None
    media_type: Optional[StorageMediaTypeEnum] = None
    model: str
    serial: Optional[str] = None
    rev: Optional[str] = None
    size: int
    vendor: Optional[NormalizedManufacturer] = None
    wwn: Optional[str] = None

    @computed_field
    @property
    def humanized_size(self) -> str:
        return f"{self.size // 10**9} GB"

    @field_validator("vendor", mode="before")
    @classmethod
    def _no_protocol_vendor(cls, v: str) -> Optional[NormalizedManufacturer]:
        """Some disks report their protocol ("ATA", "NVMe") as the vendor instead of their manufacturer."""
        return rules.disk_vendor(v)

    @field_validator("media_type", mode="before")
    @classmethod
    def _coerce_mediatype(cls, v) -> StorageMediaTypeEnum:
        mediatype_map = {
            "HDD": StorageMediaTypeEnum.rotational,
            "Rotational": StorageMediaTypeEnum.rotational,
            "SSD": StorageMediaTypeEnum.ssd,
        }

        assert v in mediatype_map
        return mediatype_map[v]


class SupportedJobTypes(BaseModel):
    besteffort: bool = False
    deploy: bool = True
    virtual: str = "ivt"


class FPGA(BaseModel):
    board_model: str
    board_vendor: NormalizedManufacturer


class GpuDevice(BaseModel):
    """One GPU model in a node, and how many of it the node has."""

    model: Optional[str] = None
    vendor: Optional[NormalizedManufacturer] = None
    count: int


class GPU(BaseModel):
    gpu: bool = False
    # Total GPUs of every model.
    gpu_count: Optional[int] = None
    # Deprecated: read `devices`. Each model in `devices`, joined by ", ".
    gpu_model: Optional[str] = None
    # Deprecated: read `devices`. Each vendor in `devices` once, joined by ", ".
    gpu_vendor: Optional[str] = None
    devices: Optional[list[GpuDevice]] = None


class VmFlavorGpu(BaseModel):
    gpu: bool = False
    gpu_count: Optional[int] = None
    gpu_allocation: Optional[GpuAllocationEnum] = None
    gpu_mig_profile: Optional[str] = None


class VmFlavor(BaseModel):
    type: str = "vm_flavor"
    uid: str
    vcpus: Optional[int] = None
    ram_size: Optional[int] = None
    humanized_ram_size: Optional[str] = None
    disk_size: Optional[int] = None
    humanized_disk_size: Optional[str] = None
    gpu: VmFlavorGpu = Field(default_factory=lambda: VmFlavorGpu(gpu=False))
    openstack_properties: Optional[dict] = None
    su_cost_per_hour: Optional[float] = None


class Node(BaseModel):
    architecture: Architecture
    bios: Bios
    boot_mode: Optional[str] = None
    chassis: Chassis
    gpu: GPU = Field(default_factory=lambda: GPU(gpu=False))
    fpga: Optional[FPGA] = None
    infiniband: bool = False
    main_memory: MainMemory
    monitoring: Monitoring
    network_adapters: list[NetworkAdapter]
    node_name: str
    admin_note: Optional[str] = None
    lease_mode: Optional[blazar.LeaseModeEnum] = None
    node_type: NodeTypeEnum
    placement: Optional[Placement] = None
    processor: Processor
    storage_devices: list[StorageDevice]
    supported_job_types: SupportedJobTypes
    type: str = "node"
    uid: UUID4

    @classmethod
    def find_gpu_from_pci(cls, data: list[inspector.pci.PciDevice]) -> GPU:
        """Find all PCIe devices of the "display" class type, excluding ones that aren't GPUs.

        GPUs with the same PCI vendor and product ID share one entry in `devices`,
        sorted by model name.
        """
        gpus = [
            (d.vendor_id, d.product_id, d.vendor_name, d.product_name)
            for d in data
            if rules.is_gpu(d.vendor_id, d.product_id, d.pci_class)
        ]
        return GPU.model_validate(rules.gpu(gpus))

    @classmethod
    def find_fpga_from_pci(cls, data: list[inspector.pci.PciDevice]) -> Optional[FPGA]:
        fpgas = [
            (d.vendor_id, d.product_id, d.vendor_name, d.product_name)
            for d in data
            if rules.is_fpga(d.vendor_id, d.product_id, d.pci_class)
        ]
        return FPGA.model_validate(rules.fpga(fpgas)) if fpgas else None

    @classmethod
    def find_processor_info(
        cls, dmi_cpus: inspector.dmi.CPU, extra_cpus: inspector.extra_hardware.CPU
    ) -> Processor:
        dmi = dmi_cpus[0]
        extra = extra_cpus.physical_0
        return Processor(
            cache_l1d=extra.l1d_cache,
            cache_l1i=extra.l1i_cache,
            cache_l2=extra.l2_cache,
            cache_l3=extra.l3_cache,
            instruction_set=extra.architecture,
            clock_speed=dmi.current_speed,
            model=dmi.version,
            vendor=dmi.manufacturer,
            version=None,
        )

    @classmethod
    def find_network_adapters(
        cls, extra_nics: list[inspector.extra_hardware.NetworkAdapter]
    ) -> list[NetworkAdapter]:
        output_list = []
        for nic in extra_nics:
            if not nic.serial or not nic.link:
                continue

            nic_model = NetworkAdapter(
                device=nic.name,
                driver=nic.driver,
                enabled=nic.link,
                interface=nic.interface,
                mac=nic.serial,
                model=nic.product,
                rate=nic.capacity,
                vendor=nic.vendor,
            )
            output_list.append(nic_model)
        output_list.sort()
        return output_list

    @classmethod
    def find_storage_devices(
        cls,
        inventory_disks: list[inspector.inventory.Disk],
        extra_disks: list[inspector.extra_hardware.Disk],
    ) -> list[inspector.extra_hardware.Disk]:
        if len(inventory_disks) != len(extra_disks):
            raise ValueError("different # of disks in inventory and extra data.")

        # Both lists come from the same inspection boot, so their device names
        # match.
        extra_by_name = {d.name: d for d in extra_disks}

        output_list = []

        for inv in inventory_disks:
            extra = extra_by_name[inv.name]

            rev = extra.smart_firmware_version
            if not rev:
                rev = extra.rev

            size_bytes = extra.size_gb * 10**9

            try:
                extra_vendor = inspector.pci.PCI_MAP.lookup_vendor(
                    extra.vendor.removeprefix("0x")
                ).vendor_name
            except (AttributeError, KeyError):
                extra_vendor = None

            if extra_vendor:
                vendor = extra_vendor
            elif inv.vendor:
                vendor = inv.vendor
            elif extra.vendor:
                vendor = extra.vendor
            else:
                vendor = None

            disk_model = StorageDevice(
                device=extra.name,
                humanized_size=inv.humanized_size,
                interface=inv.interface,
                media_type=extra.media_type,
                model=extra.model,
                rev=rev,
                serial=inv.serial,
                size=size_bytes,
                vendor=vendor,
                wwn=inv.wwn,
            )
            output_list.append(disk_model)

        # Order disks by wwn, which is globally unique. Disks without a wwn fall
        # back to their serial, which is only unique per vendor. Both are
        # stable, unlike device names such as sda or nvme0n1, which the kernel
        # assigns at boot and may change.
        def by_wwn_or_serial(disk):
            return disk.wwn or disk.serial

        return sorted(output_list, key=by_wwn_or_serial)

    @classmethod
    def from_inspector_result(
        cls, blazar_data: blazar.Host, idata: inspector.InspectorResult
    ) -> Self:
        """Generate Node object from ironic inspector data and known external data."""

        socket_count = len(idata.plugin_data.dmi.cpu)
        core_count = sum([c.core_count for c in idata.plugin_data.dmi.cpu])
        thread_count = sum([c.thread_count for c in idata.plugin_data.dmi.cpu])
        arch = Architecture(
            platform_type=idata.inventory.cpu.architecture,
            smp_size=socket_count,
            smt_size=thread_count,
        )
        bios = Bios(
            vendor=idata.plugin_data.dmi.bios.vendor,
            version=idata.plugin_data.dmi.bios.version,
            release_date=idata.plugin_data.dmi.bios.release_date,
        )
        chassis = Chassis(
            name=idata.inventory.system_vendor.product_name,
            manufacturer=idata.inventory.system_vendor.manufacturer,
            serial=idata.inventory.system_vendor.serial_number,
        )
        fpga = cls.find_fpga_from_pci(idata.plugin_data.pci_devices)
        gpu = cls.find_gpu_from_pci(idata.plugin_data.pci_devices)
        main_memory = MainMemory(
            ram_size=idata.plugin_data.extra.memory.total_size_bytes,
            humanized_ram_size=f"{idata.plugin_data.extra.memory.total_size_gib} GiB",
        )
        monitoring = Monitoring(wattmeter=False)
        
        boot_mode = idata.inventory.boot.current_boot_mode if idata.inventory.boot else None

        network_adapters = cls.find_network_adapters(idata.plugin_data.extra.network)
        infiniband = any(nic.interface == "InfiniBand" for nic in network_adapters)
        processor = cls.find_processor_info(idata.plugin_data.dmi.cpu, idata.plugin_data.extra.cpu)
        storage_devices = cls.find_storage_devices(
            idata.inventory.disks, idata.plugin_data.extra.disk
        )
        placement = Placement(
            node=blazar_data.placement_node,
            rack=blazar_data.placement_rack,
        )

        supported_job_types = SupportedJobTypes(
            besteffort=False, deploy=True, virtual="ivt"
        )

        return cls(
            architecture=arch,
            bios=bios,
            boot_mode=boot_mode,
            chassis=chassis,
            fpga=fpga,
            gpu=gpu,
            infiniband=infiniband,
            lease_mode=blazar_data.lease_mode,
            main_memory=main_memory,
            monitoring=monitoring,
            network_adapters=network_adapters,
            node_name=blazar_data.node_name,
            node_type=blazar_data.node_type,
            placement=placement,
            processor=processor,
            supported_job_types=supported_job_types,
            storage_devices=storage_devices,
            uid=blazar_data.hypervisor_hostname,
            type="node",
        )
