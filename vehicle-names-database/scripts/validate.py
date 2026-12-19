#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validate.py — 数据完整性校验
=============================

用法:
    python3 scripts/validate.py [--fix]

检查项:
  1. 所有文件均可解析为合法 JSON。
  2. 车型条目:id 唯一、字段齐全、4 语言键齐全。
  3. 车型引用的 segment / body_style / powertrain 必须存在于 vehicle_classes。
  4. 车型 brand 必须存在于 brands(英文名匹配)。
  5. 品牌 id 唯一;术语 id 唯一;跨市场异名 id 唯一。
  6. 车型 status 取值限 current / order-suspended / discontinued / concept。
  7. 待核实清单条目编号唯一。

退出码: 0 = 全部通过;1 = 存在错误。

许可: 本仓库整体采用 CC BY-SA 4.0;本脚本额外可按 MIT 使用。
"""
import json
import glob
import os
import re
import sys
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
MODELS_DIR = os.path.join(DATA_DIR, "models")
LANGS = ("en", "zh-CN", "zh-TW", "ja")
VALID_STATUS = ("current", "order-suspended", "discontinued", "concept")
OFFICIAL_ORIGIN_HOSTS = {
    "Suzuki": {"www.suzuki.co.jp", "www1.suzuki.co.jp", "www.globalsuzuki.com", "www.marutisuzuki.com"},
    # Daihatsu is included for Toyota-market rebadges whose original name came from Daihatsu (e.g. Terios).
    "Toyota": {"www.toyota.co.jp", "toyota.jp", "global.toyota", "pressroom.toyota.com", "www.toyota.com.cn", "www.daihatsu.com", "www.toyota.ca", "mag.toyota.co.uk", "www.toyota.fi"},
    "Lexus": {"www.toyota.co.jp", "global.toyota", "pressroom.lexus.com", "www.lexus.eu", "media.lexus.co.uk"},
    "Honda": {"global.honda", "www.honda.co.jp", "www.honda.com.cn"},
    # Honda's official global newsroom documents the Everus/Li Nian brand-name origin.
    "Linian": {"global.honda"},
    "Acura": {"www.acura.com"},
    "Nissan": {"www.nissan.co.jp", "faq2.nissan.co.jp", "www.nissan-global.com", "global.nissannews.com", "usa.nissannews.com", "uk.nissannews.com", "europe.nissannews.com"},
    "Mitsubishi": {"faq.mitsubishi-motors.co.jp", "www.mitsubishi-motors.com"},
    "Subaru": {"faq.subaru.jp", "www.subaru.jp", "members.subaru.jp", "www.subaru.co.jp", "www.subaru.it"},
    "Daihatsu": {"www.daihatsu.com"},
    "Dacia": {"media.dacia.com", "www.media.dacia.com"},
    "Isuzu": {"www.isuzu.co.jp"},
    # SAIC's official corporate newsroom documents the SAIC Volkswagen Viloran name origin.
    "Volkswagen": {"www.volkswagen-newsroom.com", "www.volkswagen-group.com", "www.volkswagen-vans.co.uk", "www.vw.com", "www.vw.com.mx", "www.saicmotor.com"},
    # Official INFINITI newsroom archive for manufacturer naming announcements.
    "Infiniti": {"usa.infinitinews.com"},
    "Škoda": {"www.skoda-storyboard.com"},
    # Hyundai's Russia newsroom is operated by Hyundai Motor CIS, the official regional distributor.
    # Hyundai Motor Manufacturing Czech's official company publication documents the Equus name directly.
    "Hyundai": {"www.hyundai.com", "org.hyundai.com", "www.hyundai.ru", "www.hyundai-motor.cz"},
    "Renault": {"www.renaultgroup.com", "media.renault.com", "theoriginals.renault.com", "www.press.renault.co.uk"},
    "Porsche": {"newsroom.porsche.com"},
    "Koenigsegg": {"www.koenigsegg.com"},
    "Fiat": {"www.media.stellantis.com"},
    "Ford": {"media.ford.com", "corporate.ford.com", "www.fromtheroad.ford.com", "nyheder.ford.dk"},
    # Official Kia regional sites used for primary naming explanations when global press pages are unavailable.
    "Kia": {"heritage.kia.com", "www.kiamedia.com", "worldwide.kia.com", "www.kia.com", "press.kia.com", "www.kia.sk", "www.kia.ru", "www.kia.co.za", "kia.com.ua"},
    "Genesis": {"newsroom.genesis.com"},
    "SsangYong": {"en.kg-mobility.com", "allways.kg-mobility.com"},
    # Official LADA brochures provide direct explanations for certain model names.
    "Lada": {"static.lada.ru"},
    "Peugeot": {"www.media.stellantis.com"},
    "Jeep": {"www.media.stellantis.com"},
    # Official Chrysler Canada press kit and Stellantis North America newsroom for Dodge naming history.
    "Dodge": {"www.fcapresskit.ca", "blog.stellantisnorthamerica.com"},
    # Official Proton LinkedIn account directly explains the Saga name.
    "Proton": {"www.linkedin.com"},
    "Buick": {"www.gm.com", "www.buick.com", "news.gm.com.cn"},
    "Pontiac": {"www.gm.com", "news.gm.com"},
    "GMC": {"news.gmc.com"},
    "Lincoln": {"media.lincoln.com", "www.media.lincoln.com"},
    "Alfa Romeo": {"www.media.stellantis.com"},
    "Abarth": {"www.media.stellantis.com"},
    "Alpine": {"media.alpinecars.com"},
    "Citroën": {"www.media.stellantis.com"},
    "DS": {"www.media.stellantis.com"},
    "Audi": {"www.audi.com", "uploads.audi-mediacenter.com"},
    "Aston Martin": {"www.astonmartin.com", "media.astonmartin.com"},
    # Bentley Motors' official history and heritage site directly documents the Arnage and Brooklands name origins.
    "Bentley": {"www.bentleymedia.com", "www.bentleymotors.com"},
    "Bugatti": {"newsroom.bugatti.com"},
    # Morgan Motor Company's official media site hosts its model-name history releases.
    "Morgan": {"media.morgan-motor.com"},
    "Ferrari": {"www.ferrari.com", "cdn.ferrari.com"},
    "Lamborghini": {"www.lamborghini.com", "preowned.lamborghini.com"},
    "Lotus": {"media.lotuscars.com", "www.lotuscars.com"},
    "Lancia": {"www.media.stellantis.com"},
    "Maserati": {"www.maserati.com"},
    "MINI": {"www.mini.com", "www.press.bmwgroup.com"},
    "SEAT": {"www.seat.com"},
    "Cupra": {"www.seat.com", "www.cupra.com", "www.seat-cupra-mediacenter.com"},
    # CNINFO hosts issuer-authored BYD investor-relations records used for official brand explanations.
    "BYD": {"www.denza.com", "www.byd.com", "static.cninfo.com.cn"},
    "BAIC": {"www.baicmotor.com"},
    # BAIC Group is ARCFOX's parent company; its official newsroom directly explains the Kaola model name.
    "Arcfox": {"www.arcfox.com.cn", "www.arcfoxglobal.com", "www.baicgroup.com.cn"},
    # Issuer-hosted company profile for FAW Jiefang explicitly documents the origin of its 解放 brand name.
    "FAW": {"static.cninfo.com.cn"},
    # Official automaker sites with explicit Chinese model-name explanations.
    "Coway": {"www.kaiyihome.com"},
    "ZX": {"www.zxauto.com.cn"},
    "Chery": {"www.cheryholding.com", "en.cheryholding.com", "jetourglobal.com"},
    # Hawtai's licensed Santa Fe derivatives inherit the Hyundai model name; Hyundai's official source explains that shared name.
    "Hawtai": {"www1.hyundai.com"},
    "Maxus": {"www.saicmotor.com"},
    "Roewe": {"www.saicmotor.com"},
    "Wuling": {"news.gm.com.cn"},
    "Foton": {"pickup.foton.com.cn"},
    "Forthing": {"www.dfmc.com.cn", "www.fxauto.com.cn"},
    # Dongfeng's corporate procurement portal republishes Dongfeng Automobile News and is under the dfmc.com.cn domain.
    "Dongfeng": {"www.dfmc.com.cn", "dfgh.dfmc.com.cn", "etp.dfmc.com.cn"},
    "Venucia": {"www.venucia.com", "www.dfmc.com.cn"},
    "Mazda": {"newsroom.mazda.com", "www.mazda.com", "www2.mazda.com", "www.mazda.mx"},
    # Opel's official press releases are also distributed verbatim by Presseportal/news aktuell.
    "Opel": {"www.media.stellantis.com", "www.presseportal.de"},
    "Great Wall": {"www.gwm-global.com", "www.gwm.com.cn", "res.gwm.com.cn"},
    # Official China FAW/Hongqi site hosting the brand's naming and platform announcements.
    "Hongqi": {"www.faw.com.cn"},
    # Official Haima corporate/news site with direct model-name explanations.
    "Haima": {"www.haima.com"},
    "Voyah": {"www.dfmc.com.cn", "dfgh.dfmc.com.cn"},
    "IM": {"im-cdn.immotors.com"},
    "Yutong": {"www.yutong.com.cn"},
    "MG": {"www.saicmotor.com", "mgmotor-prod.mindtouch.us"},
    "Changan": {"www.avatr.com", "www.globalchangan.com"},
    "Geely": {"dm30webimages.geely.com", "zgh.com", "www.geelyauto.com.hk", "www.galaxy-geely.com"},
    "NIO": {"www.firefly.world", "www.nio.com"},
    "AITO": {"aito.auto"},
    # GAC AION's official brand history explains the AION family mark (AI + ON).
    "Aion": {"www.aion.com.cn"},
    # SWM's official manufacturer site publishes model naming announcements.
    "SWM": {"swmmotors.com.cn", "www.swmmotors.com.cn"},
    # Official GM China newsroom; used for explicitly documented China-market Chevrolet naming.
    "Chevrolet": {"www.chevrolet.com", "www.gm.com", "news.gm.com", "news.gm.com.cn"},
    # Official Zotye corporate site; used for its explicit SR7 naming announcement.
    "Zotye": {"www.zotye.com"},
    "Cadillac": {"news.gm.com", "news.cadillac.com"},
    "Jaguar": {"media.jlr.com"},
    "Land Rover": {"media.jlr.com", "www.landrover.co.uk"},
    "McLaren": {"www.mclaren.com"},
    "Rolls-Royce": {"www.press.rolls-roycemotorcars.com"},
    "Tata": {"www.tatamotors.com"},
    # Perodua's official newsroom directly explains the Ativa name.
    "Perodua": {"www.perodua.com.my"},
    "Pagani": {"www.pagani.com"},
    "XPeng": {"www.xpeng.com"},
    "Xiaomi": {"www.mi.com", "web.vip.miui.com"},
    "Volvo": {"www.volvocars.com"},
    "BMW": {"www.press.bmwgroup.com"},
    "Mercedes-Benz": {
        "media.mercedes-benz.com",
        "www.media.mercedes-benz.com",
        "media.mercedes-benz.fr",
        "event.media.mercedes-benz.com",
        "group.mercedes-benz.com",
    },
}

_DIACRITICS = str.maketrans(
    {"ë": "e", "é": "e", "è": "e", "ü": "u", "ç": "c", "ä": "a", "ö": "o", "š": "s", "ß": "ss"}
)


def normalize_id(s):
    """品牌名 → id 前缀:小写、空格转连字符、去变音符(如 Citroën → citroen)。"""
    return s.strip().lower().replace(" ", "-").translate(_DIACRITICS)

errors = []
warnings = []


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:  # noqa: BLE001
        errors.append(f"JSON 解析失败: {os.path.relpath(path, ROOT)} -> {e}")
        return None


def build_id_sets():
    """收集可引用的 class/body/pt id。"""
    vc = load_json(os.path.join(DATA_DIR, "vehicle_classes.json"))
    refs = set()
    for section in vc.values():
        if isinstance(section, list):
            for item in section:
                if isinstance(item, dict) and item.get("id"):
                    refs.add(item["id"])
    return refs


def main():
    ref_ids = build_id_sets()
    meta = load_json(os.path.join(DATA_DIR, "meta.json"))
    brands = load_json(os.path.join(DATA_DIR, "brands.json"))
    glossary = load_json(os.path.join(DATA_DIR, "glossary.json"))
    pending = load_json(os.path.join(DATA_DIR, "pending_verification.json"))
    cross = load_json(os.path.join(MODELS_DIR, "cross_market.json"))

    if None in (meta, brands, glossary, pending, cross):
        sys.exit(1)

    # 品牌
    brand_ids = set()
    brand_en = {}
    for b in brands:
        if b["id"] in brand_ids:
            errors.append(f"品牌 id 重复: {b['id']}")
        brand_ids.add(b["id"])
        brand_en[b["names"]["en"].lower()] = b["id"]
        missing = [l for l in LANGS if l not in b["names"]]
        if missing:
            errors.append(f"品牌 {b['id']} 缺少语言键: {missing}")

    # 术语
    term_ids = set()
    for t in glossary["terms"]:
        if t["id"] in term_ids:
            errors.append(f"术语 id 重复: {t['id']}")
        term_ids.add(t["id"])
        if t.get("category") not in {c["id"] for c in glossary["categories"]}:
            errors.append(f"术语 {t['id']} 类别无效: {t.get('category')}")

    # 车型
    model_ids = set()
    models_by_id = {}
    n_models = 0
    for fname in sorted(os.listdir(MODELS_DIR)):
        if not fname.endswith(".json") or fname == "cross_market.json":
            continue
        data = load_json(os.path.join(MODELS_DIR, fname))
        if data is None:
            continue
        models = data["models"] if isinstance(data, dict) else data
        for m in models:
            n_models += 1
            mid = m.get("id", "")
            if mid in model_ids:
                errors.append(f"车型 id 重复: {mid}")
            model_ids.add(mid)
            models_by_id[mid] = m

            if not mid.startswith("model:"):
                errors.append(f"车型 id 格式错误: {mid}")
            for field in ("segment", "body_style", "powertrain"):
                if field not in m:
                    errors.append(f"车型 {mid} 缺少字段 {field}")
                elif m[field] not in ref_ids:
                    errors.append(f"车型 {mid} 引用不存在的 {field}: {m[field]}")
            if "brand" not in m:
                errors.append(f"车型 {mid} 缺少 brand")
            elif m["brand"].lower() not in brand_en:
                warnings.append(f"车型 {mid} 的品牌 {m['brand']} 不在 brands 列表(检查是否需补充品牌)")
            if "names" not in m:
                errors.append(f"车型 {mid} 缺少 names")
            else:
                missing = [l for l in LANGS if l not in m["names"]]
                if missing:
                    errors.append(f"车型 {mid} 缺少语言键: {missing}")
            if "status" in m and m["status"] not in VALID_STATUS:
                errors.append(f"车型 {mid} status 非法: {m['status']}")
            if "years" in m and not re.match(
                r"^(\d{4}\s*[-–—~]\s*(\d{4}|present|至今|現行)(\s*[,;]\s*\d{4}\s*[-–—~]\s*(\d{4}|present|至今|現行))*|\d{4}|—)$",
                str(m["years"]).strip(),
            ):
                warnings.append(f"车型 {mid} years 格式待规范: {m['years']}")
            # id 需与 brand 一致(小写英文名,忽略大小写与变音符,如 Citroën→citroen)
            expected_prefix = "model:" + normalize_id(m.get("brand", "")) + ":"
            if mid.startswith("model:") and not mid.startswith(expected_prefix):
                warnings.append(f"车型 {mid} 的 id 前缀与 brand 不一致(期望 {expected_prefix}*)")

    # 官方车名释义：只允许可追溯、按车型 ID 精确绑定的人工核验记录。
    # source_language 记录来源网页语言；canonical_name_column 指向显示官方实际解释之名称词形的名称栏，并非词源语言。
    # 优先选官方释义所解释的原始词形/词根所在栏，而不是恰好提供来源页面的语言栏。
    # 若同一名称在多栏完全相同，按有官方依据的首发/主要命名市场选栏；该市场语言未提供时，以 en 作为共享拉丁字母名称的唯一锚点。
    # 释义正文随界面语言本地化；名称栏无法可靠判定时不收录、不猜。
    origin_entries = []
    origin_paths = sorted(glob.glob(os.path.join(DATA_DIR, "name_origins*.json")))
    if not origin_paths:
        errors.append("缺少 name_origins*.json 车名释义清单")
    for path in origin_paths:
        origins_doc = load_json(path)
        if not isinstance(origins_doc, dict) or not isinstance(origins_doc.get("models"), list):
            errors.append(f"{os.path.basename(path)} 必须包含 models 数组")
        else:
            origin_entries.extend(origins_doc["models"])
    if origin_entries:
        origin_ids = set()
        for origin in origin_entries:
            if not isinstance(origin, dict):
                errors.append("name_origins.json 中的条目必须是对象")
                continue
            mid = origin.get("id", "")
            if not mid or mid in origin_ids:
                errors.append(f"车名释义 ID 缺失或重复: {mid}")
            origin_ids.add(mid)
            model = models_by_id.get(mid)
            if model is None:
                errors.append(f"车名释义引用不存在的车型: {mid}")
            elif not isinstance(model.get("brand"), str):
                errors.append(f"车名释义车型缺少有效品牌: {mid}")
            summary = origin.get("summary")
            if not isinstance(summary, dict) or any(
                not isinstance(summary.get(language), str) or not summary[language].strip()
                for language in LANGS
            ):
                errors.append(f"车名释义 {mid} 必须提供四种语言的非空简述")
            if not isinstance(origin.get("source_language"), str) or not re.fullmatch(r"[a-z]{2}(?:-[A-Z]{2})?", origin["source_language"]):
                errors.append(f"车名释义 {mid} 的 source_language 无效")
            canonical_column = origin.get("canonical_name_column")
            if canonical_column not in LANGS:
                errors.append(f"车名释义 {mid} 的 canonical_name_column 必须是四种名称列之一")
            elif model is not None:
                canonical_name = (model.get("names") or {}).get(canonical_column)
                if (
                    not isinstance(canonical_name, str)
                    or not canonical_name.strip()
                    or canonical_name.strip().casefold() in {"—", "-", "n/a", "na"}
                ):
                    errors.append(f"车名释义 {mid} 的目标语言列没有可对应的实际车名")
                explained_form = origin.get("explained_name_form")
                displayed_form = origin.get("canonical_name_form")
                if displayed_form is not None:
                    if not isinstance(displayed_form, str) or not displayed_form.strip():
                        errors.append(f"车名释义 {mid} 的 canonical_name_form 必须是非空字符串")
                    else:
                        displayed_key = re.sub(r"[\W_]+", "", displayed_form.casefold(), flags=re.UNICODE)
                        name_key = re.sub(r"[\W_]+", "", str(canonical_name or "").casefold(), flags=re.UNICODE)
                        if not displayed_key or displayed_key not in name_key:
                            errors.append(f"车名释义 {mid} 的 canonical_name_form 未出现在目标名称列 {canonical_column}")
                if explained_form is not None:
                    if not isinstance(explained_form, str) or not explained_form.strip():
                        errors.append(f"车名释义 {mid} 的 explained_name_form 必须是非空字符串")
                    else:
                        form_key = re.sub(r"[\W_]+", "", explained_form.casefold(), flags=re.UNICODE)
                        name_key = re.sub(r"[\W_]+", "", str(canonical_name or "").casefold(), flags=re.UNICODE)
                        if not form_key or (form_key not in name_key and displayed_form is None):
                            errors.append(f"车名释义 {mid} 的 explained_name_form 未出现在目标名称列 {canonical_column}，且没有官方对应的 canonical_name_form")
            if not isinstance(origin.get("source_title"), str) or not origin["source_title"].strip():
                errors.append(f"车名释义 {mid} 缺少 source_title")
            source_url = origin.get("source_url")
            parsed_url = urlparse(source_url) if isinstance(source_url, str) else None
            allowed_hosts = OFFICIAL_ORIGIN_HOSTS.get(model.get("brand"), set()) if model else set()
            if (
                parsed_url is None
                or parsed_url.scheme != "https"
                or parsed_url.hostname not in allowed_hosts
            ):
                errors.append(f"车名释义 {mid} 的来源必须是该品牌许可的 HTTPS 官方域名")

    # 跨市场异名
    alias_ids = set()
    for a in cross:
        if a["id"] in alias_ids:
            errors.append(f"异名 id 重复: {a['id']}")
        alias_ids.add(a["id"])

    # 待核实
    pv_ids = set()
    for p in pending:
        if p["id"] in pv_ids:
            errors.append(f"待核实 id 重复: {p['id']}")
        pv_ids.add(p["id"])

    print(f"检查完成: 品牌 {len(brands)} · 车型 {n_models} · 术语 {len(glossary['terms'])} · 异名 {len(cross)}")
    for w in warnings:
        print("WARN:", w)
    for e in errors:
        print("ERROR:", e)
    if errors:
        print("校验未通过。")
        sys.exit(1)
    if warnings:
        print("校验通过(含警告)。")
    else:
        print("校验全部通过。")
    sys.exit(0)


if __name__ == "__main__":
    main()
