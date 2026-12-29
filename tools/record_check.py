"""Run the central checker for one explicitly registered site and keep a summary per range."""
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import site_records
import skill_inventory

sys.path.insert(0, str(skill_inventory.ROOT / skill_inventory.SKILL / "scripts"))
import check_seo


def execute(args):
    if not args.site.is_absolute():
        raise check_seo.PlanError("--site 须为已登记入口的绝对路径")
    try:
        sites = skill_inventory.sites_from(args.config, None)
    except skill_inventory.InputError as exc:
        raise check_seo.PlanError(str(exc)) from exc
    selected = [s for s in sites if s.root == args.site.resolve() and not s.error]
    if len(selected) != 1:
        raise check_seo.PlanError("未找到该站或工作目录不唯一")
    site = selected[0]
    if args.static is not None and not args.static.resolve().is_relative_to(site.root):
        raise check_seo.PlanError("构建目录须位于所选站点内")
    source = str(args.static.resolve().relative_to(site.root)) if args.static is not None else args.local

    def link_history(scope):
        return site_records.pending_static(skill_inventory.ROOT, site, source, scope)

    result = check_seo.run(args, link_history=link_history)
    try:
        site_records.save(skill_inventory.ROOT, site, result, source)
    except (OSError, ValueError) as exc:
        raise check_seo.PlanError("无法保存本机验收摘要，请检查 .seo-local 目录和已有记录") from exc
    return result


def main(argv=None):
    parser = check_seo.parser()
    parser.description = "运行中央库工作区的检查并更新该站本机分范围摘要，不修改网站或安装目录。"
    parser.add_argument("--site", required=True, type=Path, help="本机清单中已登记的绝对路径 root")
    parser.add_argument("--config", type=Path, help="默认使用中央库 sites.local.json")
    return check_seo.main(argv, command=parser, execute=execute)


if __name__ == "__main__":
    sys.exit(main())
