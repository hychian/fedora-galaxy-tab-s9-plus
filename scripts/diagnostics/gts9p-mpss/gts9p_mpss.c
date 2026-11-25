// SPDX-License-Identifier: GPL-2.0-only
/*
 * Test only: enable the SM8550 modem remoteproc (MSS) on the Galaxy Tab S9+
 * at runtime, the way gts9u_cdsp enables the CDSP, to see whether a booted
 * and sleeping modem lets the SoC reach CX collapse as One UI does.
 * No auto boot: start it through sysfs.  Reboot is the rollback.
 */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>

static struct of_changeset mpss_changes;

static int check_memory(struct device_node *np, int index,
			phys_addr_t start, resource_size_t size)
{
	struct device_node *mem = of_parse_phandle(np, "memory-region", index);
	struct resource res;
	int ret = -EINVAL;

	if (mem && of_property_read_bool(mem, "no-map") &&
	    !of_address_to_resource(mem, 0, &res) &&
	    res.start == start && resource_size(&res) == size)
		ret = 0;
	of_node_put(mem);
	return ret;
}

static int __init gts9p_mpss_init(void)
{
	static const char * const firmware[] = {
		"qcom/sm8550/modem.mdt", "qcom/sm8550/modem_dtb.mdt",
	};
	struct device_node *np, *parent_np;
	struct platform_device *parent, *pdev;
	int ret;

	if (!of_machine_is_compatible("samsung,gts9pwifi"))
		return -ENODEV;
	np = of_find_node_by_path("/soc@0/remoteproc@4080000");
	if (!np)
		return -ENODEV;
	ret = -EINVAL;
	if (!of_device_is_compatible(np, "qcom,sm8550-mpss-pas") ||
	    check_memory(np, 0, 0x8a800000, 0x10800000) ||
	    check_memory(np, 1, 0x9b000000, 0x80000) ||
	    check_memory(np, 2, 0xd4d00000, 0x3300000))
		goto put_node;
	ret = -EBUSY;
	if (of_device_is_available(np))
		goto put_node;
	parent_np = of_get_parent(np);
	parent = of_find_device_by_node(parent_np);
	of_node_put(parent_np);
	ret = -ENODEV;
	if (!parent)
		goto put_node;

	of_changeset_init(&mpss_changes);
	ret = of_changeset_add_prop_string_array(&mpss_changes, np,
			"firmware-name", firmware, ARRAY_SIZE(firmware));
	if (!ret)
		ret = of_changeset_add_prop_bool(&mpss_changes, np, "qcom,no-auto-boot");
	if (!ret)
		ret = of_changeset_update_prop_string(&mpss_changes, np, "status", "okay");
	if (!ret)
		ret = of_changeset_apply(&mpss_changes);
	if (ret) {
		of_changeset_destroy(&mpss_changes);
		goto put_parent;
	}
	pdev = of_find_device_by_node(np);
	if (pdev)
		put_device(&pdev->dev);
	else
		pdev = of_platform_device_create(np, NULL, &parent->dev);
	pr_info("gts9p-mpss: MSS node enabled (%s)\n", pdev ? "device created" : "no device");
	ret = 0;
put_parent:
	put_device(&parent->dev);
put_node:
	of_node_put(np);
	return ret;
}
module_init(gts9p_mpss_init);
MODULE_DESCRIPTION("Test: runtime MSS enablement on the SM-X810");
MODULE_LICENSE("GPL");
