"""
JARVIS - Crystal-Clear Anatomical 3D Human Brain Visualizer
High-Definition Neural Architecture:
- Distinct Left and Right Hemispheres with prominent sagittal fissure
- Color-coded anatomical lobes:
    * Frontal Lobe (Cyan)
    * Parietal Lobe (Electric Blue)
    * Occipital Lobe (Indigo)
    * Temporal Lobe (Teal)
    * Cerebellum (Violet)
    * Brainstem (Amber)
- Structured cortical gyri folds (sharp anatomical clarity, no clutter)
- Interactive 3D mouse rotation and zoom
- Synaptic electrical action potentials
"""

import math
import random
import tkinter as tk


class NeuralBrainCanvas(tk.Canvas):
    def __init__(self, parent, width=500, height=480, **kwargs):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg="#060913",
            highlightthickness=0,
            **kwargs
        )
        self.w = width
        self.h = height
        self.center_x = width / 2
        self.center_y = height / 2 - 8

        # 3D View Angles & Camera
        self.angle_y = 0.35  # Turned slightly to display 3D depth and fissure
        self.angle_x = 0.24  # Downward tilt to show top cortical surface
        self.rotation_speed = 0.012
        self.auto_rotate = True
        self.zoom = 1.05

        # Mouse Interaction
        self.last_mouse_x = 0
        self.last_mouse_y = 0
        self.is_dragging = False

        self.state = "IDLE"  # IDLE, LISTENING, THINKING, SPEAKING, MUTED

        # Build Clean Structured Anatomical Brain
        self.nodes = self._generate_structured_brain()
        self.edges = self._build_anatomical_tracts(max_dist=0.28)
        self.impulses = self._init_impulses(count=32)

        self.pulse_phase = 0.0
        self.wave_phase = 0.0
        self.is_running = True

        # Mouse Bindings
        self.bind("<Configure>", self._on_resize)
        self.bind("<ButtonPress-1>", self._on_mouse_down)
        self.bind("<B1-Motion>", self._on_mouse_drag)
        self.bind("<ButtonRelease-1>", self._on_mouse_up)
        self.bind("<MouseWheel>", self._on_mouse_wheel)

        self._animate()

    def _on_resize(self, event):
        if event.width > 50 and event.height > 50:
            self.w = event.width
            self.h = event.height
            self.center_x = self.w / 2
            self.center_y = self.h / 2 - 8

    def _on_mouse_down(self, event):
        self.is_dragging = True
        self.last_mouse_x = event.x
        self.last_mouse_y = event.y

    def _on_mouse_drag(self, event):
        if self.is_dragging:
            dx = event.x - self.last_mouse_x
            dy = event.y - self.last_mouse_y
            self.angle_y += dx * 0.011
            self.angle_x += dy * 0.011
            self.angle_x = max(-1.2, min(1.2, self.angle_x))
            self.last_mouse_x = event.x
            self.last_mouse_y = event.y

    def _on_mouse_up(self, event):
        self.is_dragging = False

    def _on_mouse_wheel(self, event):
        if event.delta > 0:
            self.zoom = min(1.65, self.zoom * 1.08)
        else:
            self.zoom = max(0.65, self.zoom * 0.92)

    def set_state(self, new_state: str):
        self.state = new_state.upper()
        if self.state == "THINKING":
            self.rotation_speed = 0.028
        elif self.state == "LISTENING":
            self.rotation_speed = 0.018
        elif self.state == "SPEAKING":
            self.rotation_speed = 0.016
        else:
            self.rotation_speed = 0.010

    def _generate_structured_brain(self):
        """
        Generate structured anatomical coordinates for clear visualization.
        Each node has: (x, y, z, region_tag)
        """
        random.seed(2026)
        nodes = []

        # ─── 1. Left & Right Cerebral Hemispheres ──────────────────────────────
        for side in [-1, 1]:
            hemi_offset = side * 0.40  # Clear gap for the longitudinal fissure

            # Generate cortical rings along anterior-posterior axis (Z axis)
            z_steps = 14
            for zi in range(z_steps):
                # Normalized z from -0.85 (back) to +0.85 (front)
                z = -0.85 + (zi / (z_steps - 1)) * 1.70

                # Lobe classification by anterior-posterior & vertical position
                if z > 0.20:
                    region = "frontal"
                elif z < -0.35:
                    region = "occipital"
                else:
                    region = "parietal"

                # Radius varies along brain profile
                profile = math.sqrt(max(0.04, 1.0 - (z / 0.95) ** 2))
                ry = 0.65 * profile
                rx = 0.60 * profile

                # Number of nodes per ring
                ring_points = 8
                for pi in range(ring_points):
                    angle = (pi / ring_points) * math.pi * 2.0
                    x_raw = math.cos(angle) * rx
                    y_raw = math.sin(angle) * ry

                    # Flattens medial wall facing the other hemisphere
                    if (side == -1 and x_raw > 0) or (side == 1 and x_raw < 0):
                        x_raw *= 0.30

                    x = x_raw + hemi_offset
                    y = y_raw

                    # Frontal lobe rise & occipital drop
                    if z > 0:
                        y += 0.10 * z
                    else:
                        y -= 0.06 * abs(z)

                    # Anatomical Gyri Ripples
                    fold = 0.04 * math.sin(6 * x) * math.cos(6 * y) * math.sin(6 * z)
                    x += fold
                    y += fold

                    # Classify Temporal lobe on lower lateral sides
                    node_region = region
                    if -0.35 < y < 0.05 and abs(z) < 0.38 and abs(x_raw) > 0.20:
                        node_region = "temporal"
                        x += side * 0.07

                    # Skip bottom-center cavity reserved for stem & cerebellum
                    if y < -0.32 and abs(x) < 0.28:
                        continue

                    nodes.append((x, y, z, node_region))

            # ─── 2. Cerebellum (Dense cluster below occipital lobe) ───────────
            for ci in range(18):
                u = random.random()
                v = random.random()
                cz = -0.42 - u * 0.32
                cy = -0.40 - v * 0.24
                cx = hemi_offset * 0.75 + (random.random() - 0.5) * 0.26
                # Horizontal folia waves
                cy += 0.015 * math.sin(12 * cz)
                nodes.append((cx, cy, cz, "cerebellum"))

        # ─── 3. Brainstem (Central descending neural conduit) ──────────────────
        for si in range(16):
            sy = -0.34 - (si / 15.0) * 0.44
            sz = -0.06 + (random.random() - 0.5) * 0.12
            sx = (random.random() - 0.5) * 0.12
            nodes.append((sx, sy, sz, "stem"))

        # ─── 4. Corpus Callosum (Bridge connecting both hemispheres) ───────────
        for bi in range(12):
            bz = -0.20 + (bi / 11.0) * 0.50
            by = 0.02 + 0.08 * math.sin(bi / 11.0 * math.pi)
            bx = (random.random() - 0.5) * 0.16
            nodes.append((bx, by, bz, "corpus"))

        return nodes

    def _build_anatomical_tracts(self, max_dist=0.28):
        """Connect neighboring nodes along clean anatomical pathways."""
        edges = []
        n = len(self.nodes)
        for i in range(n):
            for j in range(i + 1, n):
                n1, n2 = self.nodes[i], self.nodes[j]
                dx = n1[0] - n2[0]
                dy = n1[1] - n2[1]
                dz = n1[2] - n2[2]
                dist = math.sqrt(dx * dx + dy * dy + dz * dz)

                same_side = (n1[0] * n2[0] > 0)
                is_bridge = (n1[3] == "corpus" or n2[3] == "corpus")
                is_stem = (n1[3] == "stem" and n2[3] == "stem")

                if dist < max_dist:
                    if same_side or is_bridge or is_stem:
                        edges.append((i, j, dist))
        return edges

    def _init_impulses(self, count=32):
        """Action potentials traveling along tracts."""
        impulses = []
        for _ in range(count):
            edge_idx = random.randint(0, len(self.edges) - 1)
            progress = random.random()
            speed = random.uniform(0.025, 0.060)
            direction = 1 if random.random() > 0.5 else -1
            impulses.append([edge_idx, progress, speed, direction])
        return impulses

    def _project(self, x, y, z):
        """3D to 2D projection with perspective."""
        cos_y, sin_y = math.cos(self.angle_y), math.sin(self.angle_y)
        x1 = x * cos_y - z * sin_y
        z1 = x * sin_y + z * cos_y

        cos_x, sin_x = math.cos(self.angle_x), math.sin(self.angle_x)
        y2 = y * cos_x - z1 * sin_x
        z2 = y * sin_x + z1 * cos_x

        distance = 3.6
        scale = min(self.w, self.h) * 0.72 * self.zoom
        factor = scale / (distance + z2)

        sx = self.center_x + x1 * factor
        sy = self.center_y - y2 * factor
        return sx, sy, z2

    def _animate(self):
        """Render frame loop."""
        if not self.is_running:
            return

        self.delete("all")

        if not self.is_dragging and self.auto_rotate:
            self.angle_y += self.rotation_speed

        self.pulse_phase += 0.08
        self.wave_phase += 0.12

        # Region Color Mapping
        if self.state == "MUTED":
            palette = {
                "frontal": "#334155",
                "parietal": "#475569",
                "occipital": "#334155",
                "temporal": "#475569",
                "cerebellum": "#1e293b",
                "stem": "#334155",
                "corpus": "#64748b"
            }
            synapse_color = "#0f172a"
            impulse_color = "#64748b"
            state_text_color = "#ef4444"
        elif self.state == "THINKING":
            # Golden analytical firing storm
            palette = {
                "frontal": "#fbbf24",     # Brilliant amber/gold
                "parietal": "#f59e0b",
                "occipital": "#d97706",
                "temporal": "#fcd34d",
                "cerebellum": "#b45309",
                "stem": "#fbbf24",
                "corpus": "#ffffff"
            }
            synapse_color = "#3d2902"
            impulse_color = "#ffffff"
            state_text_color = "#ffb703"
        elif self.state == "SPEAKING":
            # Quantum violet resonance
            palette = {
                "frontal": "#c084fc",
                "parietal": "#a855f7",
                "occipital": "#9333ea",
                "temporal": "#e879f9",
                "cerebellum": "#7e22ce",
                "stem": "#d8b4fe",
                "corpus": "#ffffff"
            }
            synapse_color = "#270d47"
            impulse_color = "#ffffff"
            state_text_color = "#c084fc"
        elif self.state == "LISTENING":
            # Bright cyan sensory focus
            palette = {
                "frontal": "#00f0ff",
                "parietal": "#38bdf8",
                "occipital": "#0284c7",
                "temporal": "#2dd4bf",     # Hearing cortex highlighted
                "cerebellum": "#818cf8",
                "stem": "#38bdf8",
                "corpus": "#ffffff"
            }
            synapse_color = "#053047"
            impulse_color = "#ffffff"
            state_text_color = "#00f0ff"
        else:  # IDLE
            palette = {
                "frontal": "#00f0ff",     # Cyan
                "parietal": "#0284c7",    # Deep Azure
                "occipital": "#6366f1",   # Indigo
                "temporal": "#14b8a6",    # Teal
                "cerebellum": "#a855f7",  # Violet
                "stem": "#f59e0b",        # Amber
                "corpus": "#e2e8f0"       # White
            }
            synapse_color = "#08213b"
            impulse_color = "#7dd3fc"
            state_text_color = "#38bdf8"

        # 1. Holographic HUD Rings
        base_r = 175 * self.zoom + math.sin(self.pulse_phase * 0.7) * 5
        self.create_oval(
            self.center_x - base_r, self.center_y - base_r * 0.94,
            self.center_x + base_r, self.center_y + base_r * 0.94,
            outline="#0f213a", width=1, dash=(3, 7)
        )

        # 2. State Radiating Pulse Waves
        if self.state in ("LISTENING", "SPEAKING"):
            wave_col = state_text_color
            for ring_i in range(3):
                r = base_r + (ring_i * 24 + self.wave_phase * 9) % 72
                alpha = max(0, 1 - (r - base_r) / 72)
                if alpha > 0.15:
                    self.create_oval(
                        self.center_x - r, self.center_y - r * 0.88,
                        self.center_x + r, self.center_y + r * 0.88,
                        outline=wave_col, width=1, dash=(3, 5)
                    )

        # 3. Project All 3D Nodes
        projected = []
        for x, y, z, region in self.nodes:
            sx, sy, depth = self._project(x, y, z)
            projected.append((sx, sy, depth, region))

        # 4. Draw Synaptic Tract Lines (Sorted by depth)
        edges_to_draw = []
        for i, j, dist in self.edges:
            p1, p2 = projected[i], projected[j]
            avg_depth = (p1[2] + p2[2]) / 2.0
            edges_to_draw.append((avg_depth, p1, p2))

        edges_to_draw.sort(key=lambda item: item[0])

        for depth, p1, p2 in edges_to_draw:
            width = 1 if depth < 0.2 else 2
            self.create_line(
                p1[0], p1[1], p2[0], p2[1],
                fill=synapse_color, width=width
            )

        # 5. Draw Traveling Electrochemical Impulses
        for imp in self.impulses:
            edge_idx, progress, speed, direction = imp
            p1_idx, p2_idx, _ = self.edges[edge_idx]
            p1 = projected[p1_idx]
            p2 = projected[p2_idx]

            progress += speed * direction
            if progress > 1.0 or progress < 0.0:
                direction *= -1
                progress = max(0.0, min(1.0, progress))
            imp[1] = progress
            imp[3] = direction

            ix = p1[0] + (p2[0] - p1[0]) * progress
            iy = p1[1] + (p2[1] - p1[1]) * progress
            imp_r = 2.4 if self.state == "THINKING" else 1.8
            self.create_oval(
                ix - imp_r, iy - imp_r, ix + imp_r, iy + imp_r,
                fill=impulse_color, outline=""
            )

        # 6. Draw Cortical Nodes (Back-to-front sorting for clean depth)
        nodes_sorted = sorted(enumerate(projected), key=lambda item: item[1][2])
        for idx, (sx, sy, depth, region) in nodes_sorted:
            node_r = max(1.4, min(4.2, (2.3 + depth * 1.3) * self.zoom))
            color = palette.get(region, "#919053")

            # Foreground nodes glow with halo
            if depth > 0.20:
                halo_r = node_r + (2.6 if self.state == "THINKING" else 1.4)
                self.create_oval(
                    sx - halo_r, sy - halo_r, sx + halo_r, sy + halo_r,
                    fill="", outline=color, width=1
                )

            self.create_oval(
                sx - node_r, sy - node_r, sx + node_r, sy + node_r,
                fill=color, outline=""
            )

        # 7. Holographic Status Badge & Mouse Instruction
        self.create_text(
            self.center_x, self.h - 32,
            text=f"• {self.state} •",
            fill=state_text_color,
            font=("Segoe UI", 11, "bold")
        )
        self.create_text(
            self.center_x, self.h - 14,
            text="[ Click & drag to rotate 360° • Scroll to zoom ]",
            fill="#475569",
            font=("Segoe UI", 8)
        )

        self.after(26, self._animate)

    def destroy(self):
        self.is_running = False
        super().destroy()
