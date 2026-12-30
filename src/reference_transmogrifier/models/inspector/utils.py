import re

from reference_transmogrifier.rules import DISK_NAME


disk_exclusion_regex = re.compile(r'^/dev/(?:md|pmem)')


def filter_disks(disks, match_disk_name=False):
    """
    Filter out disks that are not physical disks.

    Any device name that begins with /dev/md* or /dev/pmem* is excluded.
    """
    filtered = []
    for disk in disks:
        name = disk.get("name") if isinstance(disk, dict) else getattr(disk, "name", None)

        if name and disk_exclusion_regex.match(name):
            continue

        if not match_disk_name or DISK_NAME.match(name):
            filtered.append(disk)

    return filtered
