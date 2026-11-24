// SPDX-License-Identifier: GPL-2.0-only
/*
 * Test only: clear Hot-Plug Capable/Surprise in the SM8550 PCIe0 root
 * port's Slot Capabilities (read-only without the DesignWare DBI
 * write-enable) and re-enumerate it, so the PCI core no longer treats the
 * soldered Wi-Fi link as a native hot-plug slot and allows the root port
 * into D3 (pci_bridge_d3_possible()).
 */
#include <linux/module.h>
#include <linux/pci.h>

#define PCIE_MISC_CONTROL_1_OFF	0x8bc
#define PCIE_DBI_RO_WR_EN	BIT(0)

static int __init nohp_init(void)
{
	struct pci_dev *port = pci_get_domain_bus_and_slot(0, 0, PCI_DEVFN(0, 0));
	struct pci_bus *bus;
	u32 misc, slt, after;
	int pos;

	if (!port)
		return -ENODEV;
	pos = pci_pcie_cap(port);
	if (!pos || pci_pcie_type(port) != PCI_EXP_TYPE_ROOT_PORT) {
		pci_dev_put(port);
		return -ENODEV;
	}
	pci_read_config_dword(port, PCIE_MISC_CONTROL_1_OFF, &misc);
	pci_read_config_dword(port, pos + PCI_EXP_SLTCAP, &slt);
	pci_write_config_dword(port, PCIE_MISC_CONTROL_1_OFF, misc | PCIE_DBI_RO_WR_EN);
	pci_write_config_dword(port, pos + PCI_EXP_SLTCAP,
			       slt & ~(PCI_EXP_SLTCAP_HPC | PCI_EXP_SLTCAP_HPS));
	pci_write_config_dword(port, PCIE_MISC_CONTROL_1_OFF, misc);
	pci_read_config_dword(port, pos + PCI_EXP_SLTCAP, &after);
	pr_info("gts9p_pcie_nohp: SLTCAP %08x -> %08x (MISC1 %08x)\n", slt, after, misc);

	bus = port->bus;
	pci_dev_put(port);
	pci_lock_rescan_remove();
	port = pci_get_slot(bus, PCI_DEVFN(0, 0));
	if (port) {
		pci_stop_and_remove_bus_device(port);
		pci_dev_put(port);
	}
	pci_rescan_bus(bus);
	pci_unlock_rescan_remove();

	port = pci_get_domain_bus_and_slot(0, 0, PCI_DEVFN(0, 0));
	if (port) {
		pr_info("gts9p_pcie_nohp: re-enumerated: hotplug=%d pciehp=%d bridge_d3=%d\n",
			port->is_hotplug_bridge, port->is_pciehp, port->bridge_d3);
		pci_dev_put(port);
	}
	return 0;
}

static void __exit nohp_exit(void)
{
}

module_init(nohp_init);
module_exit(nohp_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Test: SM8550 PCIe0 root port without hot-plug capability");
