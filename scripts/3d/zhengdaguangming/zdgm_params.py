"""
圆明园「正大光明 · 主殿」参数化尺度总表（单一数据源，米制 1 营造尺 = 0.32 m）
Origin: (0, 0, 0) at main hall platform ground center; facing South (-Y).

Evidence Tiers (strictly separated per CONTRIBUTING.md):
- [文献确证]: 《钦定日下旧闻考》等明确记载七间、五间进深、周围廊、悬雍正御书「正大光明」匾
- [图咏判读]: 《圆明园四十景图咏》判读为单檐卷棚歇山灰瓦顶、凸出月台、三路踏跺与中路丹陛
- [样式雷转述]: 未见原图，按学界研究转述样式雷尺数换算（1 营造尺 = 0.32 m）
- [参数估算]: 非原档实测，待 Issue #75 牵头人复核后可在此单点修改并一键重算全殿！
"""

QING_CHI = 0.32  # 1 Qing Dynasty carpenter's chi ≈ 0.32 m

PARAMS = {
    # --- 1. 面阔 7 间 [样式雷转述: 通面阔 101.5 尺 = 32.48 m] ---
    # 尽间 13.5 尺 / 梢间 13.5 尺 / 次间 15.5 尺 / 明间 16.5 尺
    "bay_widths": [4.32, 4.32, 4.96, 5.28, 4.96, 4.32, 4.32],

    # --- 2. 进深 5 间周围廊 [样式雷转述: 金柱 38 尺 + 前后廊各 6 尺 = 50 尺 = 16.00 m] ---
    "gallery_depth": 1.92,       # 6 chi front & rear verandah
    "inner_depths": [3.84, 4.48, 3.84],  # sum = 12.16 m (38 chi)

    # --- 3. 柱网与大木高度 [檐柱高 16 尺样式雷转述；径/额枋按官式权衡估算] ---
    "eave_col_h": 5.12,          # 16 chi
    "eave_col_r": 0.27,          # ~0.54 m diameter main hall eave column
    "architrave_h": 0.56,        # 大额枋高（承托金龙和玺彩画）
    "small_beam_h": 0.34,        # 小额枋高
    "pingbanfang_h": 0.14,       # 平板枋高（承托五踩斗栱）
    "dougong_h": 0.72,           # 五踩重昂斗栱总高

    # --- 4. 台基与月台 [参数估算，待 Issue #75 确认] ---
    "plat_h": 1.76,              # 三层汉白玉须弥座台基总高（可调如 1.60 / 1.92 m）
    "plat_margin_x": 2.00,       # 台基较端柱向外扩出（通宽 32.48 + 4.00 = 36.48 m）
    "plat_margin_y": 2.00,       # 台基较南北檐柱向外扩出
    "moon_w": 23.20,             # 南向凸出月台宽度
    "moon_proj": 8.20,           # 月台自正殿南台边向南探出深度
    "danbi_w": 3.40,             # 中路踏跺内汉白玉丹陛御路宽
    "stair_proj": 3.20,          # 南向三路垂带踏跺水平投影长度

    # --- 5. 十檩卷棚歇山屋顶 [图咏判读 + 官式举折估算，待 Issue #75 确认] ---
    "eave_overhang": 2.15,       # 上檐出挑
    "shoushan": 1.15,            # 歇山正收山（自端柱中线内收）
    "roof_rise": 4.45,           # 卷棚顶总举高（脊顶 Z ≈ plat_h + eave_col_h + dougong_h + roof_rise）
}


def derived(p=PARAMS):
    total_w = sum(p["bay_widths"])
    total_d = 2.0 * p["gallery_depth"] + sum(p["inner_depths"])
    # X column axis coordinates (8 columns across 7 bays)
    xs = [-0.5 * total_w]
    for w in p["bay_widths"]:
        xs.append(xs[-1] + w)
    # Y column axis coordinates (6 rows across 5 bays, South = -Y, North = +Y)
    ys = [-0.5 * total_d]
    for d in [p["gallery_depth"], *p["inner_depths"], p["gallery_depth"]]:
        ys.append(ys[-1] + d)
    z_plat = p["plat_h"]
    z_col_top = z_plat + p["eave_col_h"]
    z_dg_top = z_col_top + p["pingbanfang_h"] + p["dougong_h"]
    return {
        "total_w": total_w,
        "total_d": total_d,
        "col_xs": xs,
        "col_ys": ys,
        "z_plat": z_plat,
        "z_col_top": z_col_top,
        "z_dg_top": z_dg_top,
    }
