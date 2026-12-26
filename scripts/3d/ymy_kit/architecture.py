"""
Parametric bmesh builders for Qing-dynasty imperial architecture and garden landscapes:
Sumeru platforms, column grids, curved hip-and-gable / rolled-ridge roofs, courtyard
halls, covered corridors, marble arch bridges, and tree clusters.
"""

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from .photoreal import add_feathered_tree, apply_world_box_uvs


class MeshGroup:
    """Batch primitives into a single clean mesh object per architectural assembly."""

    def __init__(self, name, mats_dict):
        self.name = name
        self.mats_dict = mats_dict
        self.mat_order = []
        self.mat_idx = {}
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")

    def _mi(self, mk):
        if mk not in self.mat_idx:
            self.mat_idx[mk] = len(self.mat_order)
            self.mat_order.append(mk)
        return self.mat_idx[mk]

    def add_uv_quad(self, p00, p10, p11, p01, mk, u0=0.0, u1=1.0, v0=0.0, v1=1.0, smooth=False):
        """Create a quad with explicit UV mapping (preserved by world-space box UV pass)."""
        mi = self._mi(mk)
        verts = [self.bm.verts.new(Vector(p)) for p in (p00, p10, p11, p01)]
        f = self.bm.faces.new(verts)
        f.material_index = mi
        f.smooth = smooth
        for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            loop[self.uv_layer].uv = uv
        return f

    def add_box(self, center, size, mk, rot_z=0.0, rot_y=0.0):
        mi = self._mi(mk)
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_y, 4, "Y")
            @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        )
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        vs = set(res["verts"])
        for f in self.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    def add_cylinder(self, center, radius, height, mk, segments=12, rot_x=0.0, rot_y=0.0, rot_z=0.0):
        mi = self._mi(mk)
        m = (
            Matrix.Translation(Vector(center))
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(rot_y, 4, "Y")
            @ Matrix.Rotation(rot_x, 4, "X")
        )
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=True,
            cap_tris=False,
            segments=segments,
            radius1=radius,
            radius2=radius,
            depth=height,
            matrix=m,
        )
        vs = set(res["verts"])
        for f in self.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    def add_cone(self, center, r1, r2, height, mk, segments=12):
        mi = self._mi(mk)
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=True,
            cap_tris=False,
            segments=segments,
            radius1=r1,
            radius2=r2,
            depth=height,
            matrix=Matrix.Translation(Vector(center)),
        )
        vs = set(res["verts"])
        for f in self.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    def add_sphere(self, center, radius, scale_xyz, mk, seg=10, ring=7):
        mi = self._mi(mk)
        m = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((scale_xyz[0], scale_xyz[1], scale_xyz[2], 1.0))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=ring, radius=radius, matrix=m)
        vs = set(res["verts"])
        for f in self.bm.faces:
            if all(v in vs for v in f.verts):
                f.material_index = mi

    def add_xumizuo_platform(self, cx, cy, z0, w, d, h=1.0, balustrades=True):
        """Build a white-marble Sumeru platform (three-part waisted plinth + apron steps)."""
        lower_h = h * 0.42
        waist_h = h * 0.24
        upper_h = h - lower_h - waist_h
        self.add_box((cx, cy, z0 + lower_h * 0.5), (w, d, lower_h), "marble_aged")
        self.add_box((cx, cy, z0 + lower_h + waist_h * 0.5), (w - 0.36, d - 0.36, waist_h), "marble_white")
        self.add_box((cx, cy, z0 + lower_h + waist_h + upper_h * 0.5), (w - 0.14, d - 0.14, upper_h), "marble_white")
        top_z = z0 + h
        self.add_box((cx, cy, top_z - 0.04), (w - 0.42, d - 0.42, 0.08), "paving_court")

        if balustrades and w >= 6.0 and d >= 5.0:
            rx0 = cx - w * 0.5 + 0.25
            rx1 = cx + w * 0.5 - 0.25
            ry0 = cy - d * 0.5 + 0.25
            ry1 = cy + d * 0.5 - 0.25

            def rail_seg(p0, p1):
                dx, dy = p1[0] - p0[0], p1[1] - p0[1]
                ln = math.hypot(dx, dy)
                if ln < 0.45:
                    return
                ang = math.atan2(dy, dx)
                mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
                # Marble slab panel (华板) + top handrail (寻杖)
                self.add_box((mx, my, top_z + 0.36), (ln, 0.11, 0.52), "marble_white", rot_z=ang)
                self.add_box((mx, my, top_z + 0.70), (ln + 0.08, 0.18, 0.10), "marble_white", rot_z=ang)
                n_p = max(1, int(round(ln / 2.1)))
                for i in range(n_p + 1):
                    t = i / n_p
                    px = p0[0] + dx * t
                    py = p0[1] + dy * t
                    self.add_box((px, py, top_z + 0.50), (0.20, 0.20, 1.00), "marble_white", rot_z=ang)
                    self.add_box((px, py, top_z + 1.06), (0.24, 0.24, 0.14), "marble_aged", rot_z=ang)

            gap = min(3.2, w * 0.28)
            rail_seg((rx0, ry0), (cx - gap * 0.5, ry0))
            rail_seg((cx + gap * 0.5, ry0), (rx1, ry0))
            rail_seg((rx0, ry1), (rx1, ry1))
            rail_seg((rx0, ry0), (rx0, ry1))
            rail_seg((rx1, ry0), (rx1, ry1))

        # South front steps + sloped marble cheek curbs (垂带石)
        steps = 4
        step_d = 1.4
        step_w = min(3.6, w * 0.34)
        for i in range(steps):
            sh = h * (1.0 - i / steps)
            sy = cy - d * 0.5 - (i + 0.5) * (step_d / steps)
            self.add_box((cx, sy, z0 + sh * 0.5), (step_w, step_d / steps + 0.02, sh), "marble_white")
        for sx in (-1.0, 1.0):
            curb_x = cx + sx * (step_w * 0.5 + 0.18)
            self.add_box((curb_x, cy - d * 0.5 - step_d * 0.5, z0 + h * 0.52), (0.32, step_d + 0.18, h * 0.96), "marble_aged")
            self.add_box((curb_x, cy - d * 0.5 - step_d - 0.06, z0 + 0.42), (0.36, 0.36, 0.84), "marble_white")
        return top_z

    def add_column_grid(self, cx, cy, z_base, span_w, depth, bays, col_h=3.6, col_r=0.17, rot_z=0.0):
        """Place symmetrical front/rear imperial-red timber columns and architrave beams."""
        cos_r = math.cos(rot_z)
        sin_r = math.sin(rot_z)

        def to_world(lx, ly):
            return cx + lx * cos_r - ly * sin_r, cy + lx * sin_r + ly * cos_r

        bay_w = span_w / max(1, bays)
        for i in range(bays + 1):
            lx = -span_w * 0.5 + i * bay_w
            for ly in (-depth * 0.5, depth * 0.5):
                wx, wy = to_world(lx, ly)
                self.add_cylinder((wx, wy, z_base + col_h * 0.5), col_r, col_h, "timber_red", segments=10)
                self.add_cylinder((wx, wy, z_base + 0.08), col_r * 1.45, 0.16, "marble_white", segments=10)

        # Architraves + polychrome eave lintels
        for ly in (-depth * 0.5, depth * 0.5):
            wx, wy = to_world(0.0, ly)
            self.add_box((wx, wy, z_base + col_h - 0.16), (span_w + 0.5, 0.34, 0.38), "eave_painted", rot_z=rot_z)
        for lx in (-span_w * 0.5, span_w * 0.5):
            wx, wy = to_world(lx, 0.0)
            self.add_box((wx, wy, z_base + col_h - 0.16), (0.34, depth + 0.3, 0.38), "eave_painted", rot_z=rot_z)

        # Recessed core wall & articulated front lattice bays (wainscot + mullions + warm paper)
        wx, wy = to_world(0.0, 0.0)
        self.add_box((wx, wy, z_base + col_h * 0.48), (span_w - 0.4, depth - 1.2, col_h * 0.94), "wall_palace_red", rot_z=rot_z)
        ly_front = -depth * 0.5 + 0.38
        has_paper = "window_paper" in self.mats_dict
        for i in range(bays):
            bx0 = -span_w * 0.5 + i * bay_w + 0.20
            bx1 = bx0 + bay_w - 0.40
            bxc = (bx0 + bx1) * 0.5
            bw = bx1 - bx0
            if bw < 0.5:
                continue
            # Lower solid wainscot sill (裙板) + transom rail (中槛)
            w_p, w_y = to_world(bxc, ly_front)
            self.add_box((w_p, w_y, z_base + col_h * 0.16), (bw, 0.14, col_h * 0.30), "timber_lattice", rot_z=rot_z)
            self.add_box((w_p, w_y, z_base + col_h * 0.72), (bw, 0.16, 0.12), "timber_lattice", rot_z=rot_z)
            # Warm translucent window paper behind upper lattice
            p_x, p_y = to_world(bxc, ly_front + 0.06)
            self.add_box((p_x, p_y, z_base + col_h * 0.56), (bw - 0.08, 0.05, col_h * 0.50), "window_paper" if has_paper else "marble_white", rot_z=rot_z)
            # Vertical lattice mullions (隔扇边梃)
            n_m = max(2, min(4, int(round(bw / 0.85))))
            for m_i in range(n_m + 1):
                mx = bx0 + (m_i / n_m) * bw
                m_wx, m_wy = to_world(mx, ly_front)
                self.add_box((m_wx, m_wy, z_base + col_h * 0.45), (0.075, 0.14, col_h * 0.84), "timber_lattice", rot_z=rot_z)

    def add_qing_roof(self, cx, cy, z_eave, w, d, ridge_h=3.2, tile_mk="glaze_yellow", trim_mk=None, rolled=False, rot_z=0.0, skip_ridge=False):
        """
        Build a Qing pitched roof with concave Juzhe curve, upturned corner eaves,
        ridge line, and optional green/yellow edge trim.
        """
        trim = trim_mk or tile_mk
        ov = 1.15
        rw = w + ov * 2.0
        rd = d + ov * 2.0
        half_w = rw * 0.5
        half_d = rd * 0.5
        ridge_half_x = max(0.6, half_w - half_d * 0.55)

        segs_y = 6
        cos_r = math.cos(rot_z)
        sin_r = math.sin(rot_z)

        def rot_pt(lx, ly, lz):
            return Vector((cx + lx * cos_r - ly * sin_r, cy + lx * sin_r + ly * cos_r, z_eave + lz))

        rib_mk = {
            "glaze_yellow": "glaze_yellow_rib",
            "glaze_green": "glaze_green_rib",
            "glaze_blue": "glaze_blue_rib",
            "roof_gray": "roof_gray_rib",
        }.get(tile_mk, tile_mk)
        # 瓦垄分带数按檐口（最宽处）固定，整坡贯通——逐行重算会在脊部变窄时错位成棋盘格
        ns_fixed = max(2, min(26, int(round(half_w / 0.85))))

        # Front & rear concave Juzhe slopes (striped per 瓦垄 for tile-ridge relief)
        for side in (-1.0, 1.0):
            rows = []
            for iy in range(segs_y + 1):
                u = iy / segs_y
                # Concave juzhe curve; soften apex when rolled=True
                z_curve = (u ** 1.45) * ridge_h
                if rolled and u > 0.85:
                    z_curve -= (u - 0.85) * 0.25 * ridge_h
                ly = side * half_d * (1.0 - u)
                xw = half_w * (1.0 - u) + ridge_half_x * u
                corner_lift = 0.24 * (1.0 - u) ** 2
                p_l = rot_pt(-xw, ly, z_curve + corner_lift)
                p_c = rot_pt(0.0, ly, z_curve)
                p_r = rot_pt(xw, ly, z_curve + corner_lift)
                rows.append((
                    self.bm.verts.new(p_l),
                    self.bm.verts.new(p_c),
                    self.bm.verts.new(p_r),
                ))
            for iy in range(segs_y):
                if iy == 0:
                    # eave edge keeps a solid trim band
                    mi = self._mi(trim)
                    for col in (0, 1):
                        v0 = rows[iy][col]
                        v1 = rows[iy][col + 1]
                        v2 = rows[iy + 1][col + 1]
                        v3 = rows[iy + 1][col]
                        quad = [v0, v1, v2, v3] if side < 0 else [v3, v2, v1, v0]
                        f = self.bm.faces.new(quad)
                        f.material_index = mi
                    continue
                for col in (0, 1):
                    v0 = rows[iy][col].co.copy()
                    v1 = rows[iy][col + 1].co.copy()
                    v3 = rows[iy + 1][col].co.copy()
                    v2 = rows[iy + 1][col + 1].co.copy()
                    ns = ns_fixed
                    for k in range(ns):
                        t0 = k / ns
                        t1 = (k + 1) / ns
                        pts = (v0.lerp(v1, t0), v0.lerp(v1, t1), v3.lerp(v2, t1), v3.lerp(v2, t0))
                        vs = [self.bm.verts.new(pt) for pt in pts]
                        quad = vs if side < 0 else [vs[3], vs[2], vs[1], vs[0]]
                        f = self.bm.faces.new(quad)
                        f.material_index = self._mi(tile_mk if k % 2 == 0 else rib_mk)

        # Hip end triangles + trim ribs
        for sx in (-1.0, 1.0):
            v_f = self.bm.verts.new(rot_pt(sx * half_w, -half_d, 0.24))
            v_b = self.bm.verts.new(rot_pt(sx * half_w, half_d, 0.24))
            v_r = self.bm.verts.new(rot_pt(sx * ridge_half_x, 0.0, ridge_h))
            f = self.bm.faces.new([v_f, v_b, v_r] if sx > 0 else [v_b, v_f, v_r])
            f.material_index = self._mi(tile_mk)

        # Ridge beam + Chiwen dragon finials (omitted when rolled / lower eaves of multi-eave roofs)
        if not rolled and not skip_ridge:
            self.add_box((cx, cy, z_eave + ridge_h + 0.16), (ridge_half_x * 2.0, 0.30, 0.34), trim, rot_z=rot_z)
            for sx in (-1.0, 1.0):
                wx = cx + sx * (ridge_half_x - 0.1) * cos_r
                wy = cy + sx * (ridge_half_x - 0.1) * sin_r
                self.add_box((wx, wy, z_eave + ridge_h + 0.45), (0.34, 0.34, 0.55), trim, rot_z=rot_z)

    def add_pyramid_roof(self, cx, cy, z_eave, size, ridge_h=2.4, tile_mk="glaze_yellow", trim_mk=None, rot_z=0.0):
        """四角攒尖顶：四面坡按瓦垄逐条分带汇于中央宝顶（方亭用，无正脊与吻兽）。"""
        trim = trim_mk or tile_mk
        ov = 0.95
        half = size * 0.5 + ov
        cos_r = math.cos(rot_z)
        sin_r = math.sin(rot_z)

        def W(lx, ly, lz):
            return Vector((cx + lx * cos_r - ly * sin_r, cy + lx * sin_r + ly * cos_r, z_eave + lz))

        rib_mk = {
            "glaze_yellow": "glaze_yellow_rib",
            "glaze_green": "glaze_green_rib",
            "glaze_blue": "glaze_blue_rib",
            "roof_gray": "roof_gray_rib",
        }.get(tile_mk, tile_mk)
        lift = 0.22
        apex_pt = W(0.0, 0.0, ridge_h)
        apex = self.bm.verts.new(apex_pt)
        corners = [(-half, -half), (half, -half), (half, half), (-half, half)]
        ns = max(2, min(22, int(round((2.0 * half) / 0.85))))
        for i in range(4):
            ax, ay = corners[i]
            bx, by = corners[(i + 1) % 4]
            pa = W(ax, ay, lift)
            pb = W(bx, by, lift)
            out = Vector((ax + bx, ay + by, 0.0))
            for k in range(ns):
                t0 = k / ns
                t1 = (k + 1) / ns
                p0 = pa.lerp(pb, t0)
                p1 = pa.lerp(pb, t1)
                v0 = self.bm.verts.new(p0)
                v1 = self.bm.verts.new(p1)
                # 保证朝外法线
                nrm = (p1 - p0).cross(apex_pt - p0)
                tri = [v0, v1, apex] if nrm.dot(out) >= 0 else [v1, v0, apex]
                f = self.bm.faces.new(tri)
                f.material_index = self._mi(tile_mk if k % 2 == 0 else rib_mk)
        # 檐口一圈 trim 压边 + 宝顶
        for sx, sy, w_, d_ in ((0, -half, 2 * half + 0.3, 0.28), (0, half, 2 * half + 0.3, 0.28),
                               (-half, 0, 0.28, 2 * half + 0.3), (half, 0, 0.28, 2 * half + 0.3)):
            wx, wy = cx + sx * cos_r - sy * sin_r, cy + sx * sin_r + sy * cos_r
            self.add_box((wx, wy, z_eave + 0.06), (w_, d_, 0.16), trim, rot_z=rot_z)
        self.add_cylinder((cx, cy, z_eave + ridge_h + 0.30), 0.17, 0.55, trim, segments=8)
        self.add_sphere((cx, cy, z_eave + ridge_h + 0.66), 0.23, (1.0, 1.0, 1.0), trim, seg=10, ring=7)

    def add_eave_bracket_band(self, cx, cy, z_eave, span_w, depth, bays, rot_z=0.0):
        """Painted architrave band (额枋彩画带) plus a dougong bracket row under the eave."""
        cos_r = math.cos(rot_z)
        sin_r = math.sin(rot_z)

        def W(lx, ly):
            return (cx + lx * cos_r - ly * sin_r, cy + lx * sin_r + ly * cos_r)

        self.add_box((cx, cy, z_eave - 0.32), (span_w + 1.25, depth + 1.25, 0.44), "eave_painted", rot_z=rot_z)
        # Explicit UV-mapped Hexi painted architrave faces along front/rear/sides
        if "hexi_beam" in self.mats_dict:
            hw = (span_w + 1.27) * 0.5
            hd = (depth + 1.27) * 0.5
            zb, zt = z_eave - 0.54, z_eave - 0.10
            u_rep_x = max(1.0, round(bays))
            u_rep_y = max(1.0, round(depth / max(2.5, span_w / max(1, bays))))
            p00 = (*W(-hw, -hd), zb); p10 = (*W(hw, -hd), zb); p11 = (*W(hw, -hd), zt); p01 = (*W(-hw, -hd), zt)
            self.add_uv_quad(p00, p10, p11, p01, "hexi_beam", 0.0, u_rep_x, 0.0, 1.0)
            p00 = (*W(hw, hd), zb); p10 = (*W(-hw, hd), zb); p11 = (*W(-hw, hd), zt); p01 = (*W(hw, hd), zt)
            self.add_uv_quad(p00, p10, p11, p01, "hexi_beam", 0.0, u_rep_x, 0.0, 1.0)
            p00 = (*W(-hw, hd), zb); p10 = (*W(-hw, -hd), zb); p11 = (*W(-hw, -hd), zt); p01 = (*W(-hw, hd), zt)
            self.add_uv_quad(p00, p10, p11, p01, "hexi_beam", 0.0, u_rep_y, 0.0, 1.0)
            p00 = (*W(hw, -hd), zb); p10 = (*W(hw, hd), zb); p11 = (*W(hw, hd), zt); p01 = (*W(hw, -hd), zt)
            self.add_uv_quad(p00, p10, p11, p01, "hexi_beam", 0.0, u_rep_y, 0.0, 1.0)
        n = max(3, int(round((span_w + 0.9) / 1.35)))
        has_gold = "bronze_gold" in self.mats_dict
        for i in range(n):
            t = (i + 0.5) / n - 0.5
            lx = t * (span_w + 1.0)
            for sy in (-1.0, 1.0):
                wp = W(lx, sy * (depth * 0.5 + 0.62))
                self.add_box((wp[0], wp[1], z_eave - 0.07), (0.34, 0.42, 0.24), "eave_painted", rot_z=rot_z)
                wp2 = W(lx, sy * (depth * 0.5 + 0.78))
                self.add_box((wp2[0], wp2[1], z_eave + 0.06), (0.24, 0.34, 0.14), "bronze_gold" if has_gold else "eave_painted", rot_z=rot_z)
        m = max(2, int(round((depth + 0.9) / 1.35)))
        for i in range(m):
            t = (i + 0.5) / m - 0.5
            ly = t * (depth + 1.0)
            for sx in (-1.0, 1.0):
                wp = W(sx * (span_w * 0.5 + 0.62), ly)
                self.add_box((wp[0], wp[1], z_eave - 0.07), (0.42, 0.34, 0.24), "eave_painted", rot_z=rot_z)
                wp2 = W(sx * (span_w * 0.5 + 0.78), ly)
                self.add_box((wp2[0], wp2[1], z_eave + 0.06), (0.34, 0.24, 0.14), "bronze_gold" if has_gold else "eave_painted", rot_z=rot_z)

    def add_courtyard_hall(self, cx, cy, z0=0.0, bays=5, bay_w=3.8, depth=9.5, col_h=3.8, tile_mk="glaze_yellow", trim_mk=None, rolled=False, rot_z=0.0):
        """Compose a complete Qing hall: Sumeru plinth + columns + eave band + pitched roof."""
        span_w = bays * bay_w
        top_z = self.add_xumizuo_platform(cx, cy, z0, span_w + 3.2, depth + 2.8, h=1.05, balustrades=(bays >= 5))
        self.add_column_grid(cx, cy, top_z, span_w, depth, bays, col_h=col_h, rot_z=rot_z)
        self.add_eave_bracket_band(cx, cy, top_z + col_h, span_w, depth, bays, rot_z=rot_z)
        self.add_qing_roof(cx, cy, top_z + col_h, span_w, depth, ridge_h=depth * 0.34, tile_mk=tile_mk, trim_mk=trim_mk, rolled=rolled, rot_z=rot_z)
        return top_z

    def add_corridor(self, p0, p1, z0=0.0, width=2.4, height=3.1, tile_mk="roof_gray", trim_mk="glaze_green"):
        """Add a covered winding veranda corridor between 2D points p0=(x0,y0) and p1=(x1,y1)."""
        dx = p1[0] - p0[0]
        dy = p1[1] - p0[1]
        length = math.hypot(dx, dy)
        if length < 0.2:
            return
        ang = math.atan2(dy, dx)
        cx = (p0[0] + p1[0]) * 0.5
        cy = (p0[1] + p1[1]) * 0.5
        self.add_box((cx, cy, z0 + 0.16), (length + 0.4, width + 0.5, 0.32), "marble_white", rot_z=ang)
        n_bays = max(1, round(length / 3.0))
        for i in range(n_bays + 1):
            t = i / n_bays - 0.5
            lx = t * length
            for sy in (-width * 0.42, width * 0.42):
                wx = cx + lx * math.cos(ang) - sy * math.sin(ang)
                wy = cy + lx * math.sin(ang) + sy * math.cos(ang)
                self.add_cylinder((wx, wy, z0 + 0.32 + height * 0.5), 0.10, height, "timber_red", segments=8)
        self.add_qing_roof(cx, cy, z0 + 0.32 + height, length, width, ridge_h=0.9, tile_mk=tile_mk, trim_mk=trim_mk, rolled=True, rot_z=ang)

    def add_marble_bridge(self, cx, cy, z_water=0.0, span=9.0, width=3.4, arch_rise=1.45, rot_z=0.0):
        """Build a stepped single-arch white-marble garden bridge with balustrade posts."""
        steps = 9
        cos_r = math.cos(rot_z)
        sin_r = math.sin(rot_z)
        for i in range(steps):
            u = i / (steps - 1) - 0.5
            lx = u * span
            arch_z = z_water + 0.35 + arch_rise * (1.0 - (2.0 * u) ** 2)
            seg_w = span / steps + 0.18
            wx = cx + lx * cos_r
            wy = cy + lx * sin_r
            self.add_box((wx, wy, arch_z - 0.20), (seg_w, width, 0.40), "marble_white", rot_z=rot_z)
            for sy in (-width * 0.46, width * 0.46):
                px = wx - sy * sin_r
                py = wy + sy * cos_r
                self.add_box((px, py, arch_z + 0.40), (0.16, 0.16, 0.80), "marble_white", rot_z=rot_z)

    def add_tree_cluster(self, spots, style="pine", seed=42):
        """Populate sculpted Qing garden trees with gnarled branches & RGBA feathered foliage cards."""
        rng = random.Random(seed)
        leaf_mk = {"pine": "pine_leaf", "willow": "willow_leaf", "ginkgo": "ginkgo_autumn", "autumn": "ginkgo_autumn"}.get(style, "pine_leaf")
        bark_mi = self._mi("bark_brown")
        leaf_mi = self._mi(leaf_mk)
        for x, y, z0 in spots:
            sc = rng.uniform(0.86, 1.18)
            add_feathered_tree(self.bm, self.uv_layer, bark_mi, leaf_mi, x, y, z0, style=style, scale=sc, rng=rng)

    def finalize(self):
        """Convert accumulated bmesh geometry into a Blender mesh object with world-space UVs."""
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        for mk in self.mat_order:
            obj.data.materials.append(self.mats_dict[mk])
        apply_world_box_uvs([obj])
        return obj
