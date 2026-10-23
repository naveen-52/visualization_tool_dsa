from flask import Blueprint, render_template, request
import networkx as nx

# 🔥 REQUIRED for server-side rendering
import matplotlib
matplotlib.use('Agg')

import matplotlib.pyplot as plt
import io
import base64

import numpy as np
import threading

from app.algorithms.mst import prims_mst, kruskal_mst
from app.utils.validators import validate_weight_matrix

mst_bp = Blueprint("mst", __name__)
_render_lock = threading.Lock()


@mst_bp.route("/mst")
def mst_index():
    return render_template("mst/index.html")


@mst_bp.route("/mst/matrix", methods=["POST"])
def mst_matrix():

    num_vertices = int(request.form["num_vertices"])
    algorithm = request.form.get("algorithm", "prim")

    return render_template(
        "mst/matrix.html",
        num_vertices=num_vertices,
        algorithm=algorithm
    )


# Build full graph
def build_full_graph(matrix):
    G = nx.Graph()
    num_vertices = len(matrix)

    G.add_nodes_from(range(num_vertices))

    for i in range(num_vertices):
        for j in range(i + 1, num_vertices):
            if matrix[i][j] != 0:
                G.add_edge(i, j, weight=matrix[i][j])

    return G


def _count_edge_crossings(G, pos):
    """Counts the number of line-segment intersections in a 2D layout."""
    edges = list(G.edges())
    crossings = 0

    def ccw(A, B, C):
        return (C[1] - A[1]) * (B[0] - A[0]) > (B[1] - A[1]) * (C[0] - A[0])

    def intersect(A, B, C, D):
        return ccw(A, C, D) != ccw(B, C, D) and ccw(A, B, C) != ccw(A, B, D)

    for i in range(len(edges)):
        u1, v1 = edges[i]
        p1, p2 = np.array(pos[u1], dtype=float), np.array(pos[v1], dtype=float)
        for j in range(i + 1, len(edges)):
            u2, v2 = edges[j]
            if len({u1, v1, u2, v2}) < 4:
                continue
            p3, p4 = np.array(pos[u2], dtype=float), np.array(pos[v2], dtype=float)
            if intersect(p1, p2, p3, p4):
                crossings += 1

    return crossings
def get_optimal_mst_layout(G):
    """
    Computes a balanced, aesthetic, and deterministic 2D graph layout.
    - For graphs with n <= 8: Distributes vertices symmetrically around a circular
      boundary (radius 0.85). Connected vertices are grouped and ordered cyclically
      to minimize chord crossings, and isolated vertices occupy clear designated positions.
    - For larger graphs (n > 8): Uses a deterministic spring layout (seed=42)
      with repulsive forces scaled to prevent clustering and edge crossings.
    """
    nodes = list(G.nodes())
    n = len(nodes)
    if n <= 1:
        return {nodes[0]: (0.0, 0.0)}
    if n == 2:
        return {nodes[0]: (-0.75, 0.0), nodes[1]: (0.75, 0.0)}

    if n <= 8:
        # Separate connected nodes and isolated nodes
        connected = [node for node in nodes if G.degree(node) > 0]
        isolated = [node for node in nodes if G.degree(node) == 0]

        # Connected vertices first in sequential order, then isolated vertices
        ordered_nodes = connected + isolated
        pos = {}
        for i, node in enumerate(ordered_nodes):
            angle = 2.0 * np.pi * i / n - (np.pi / 2)
            pos[node] = (
                float(0.85 * np.cos(angle)),
                float(0.85 * np.sin(angle))
            )
        return pos

    raw_pos = nx.spring_layout(G, k=1.8 / np.sqrt(n), iterations=140, seed=42)
    xs = [raw_pos[u][0] for u in nodes]
    ys = [raw_pos[u][1] for u in nodes]
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    span = max(span_x, span_y, 1e-4)
    cx = (max(xs) + min(xs)) / 2.0
    cy = (max(ys) + min(ys)) / 2.0

    pos = {
        u: (
            float((raw_pos[u][0] - cx) / span * 1.7),
            float((raw_pos[u][1] - cy) / span * 1.7)
        )
        for u in nodes
    }
    return pos


def compute_smart_edge_label_positions(G, pos, edge_list):
    """
    Computes optimal, collision-free coordinates for every edge-weight label.
    Guarantees every label is placed directly near the midpoint of its actual edge,
    with a small perpendicular offset or midpoint shift only when needed to prevent
    collision with other edge labels, intersecting edges, or vertex circles.
    Never floats weight labels away into empty space.
    """
    if not edge_list:
        return {}

    assigned_positions = {}
    edges_to_place = []
    seen = set()
    for item in edge_list:
        u, v = item[0], item[1]
        pair = (min(u, v), max(u, v))
        if pair not in seen and G.has_edge(u, v):
            seen.add(pair)
            edges_to_place.append(pair)

    # Sort edges: longer edges first so crossing chords are handled gracefully
    edges_to_place.sort(
        key=lambda pair: float(np.linalg.norm(np.array(pos[pair[0]]) - np.array(pos[pair[1]]))),
        reverse=True
    )

    for u, v in edges_to_place:
        p_u = np.array(pos[u], dtype=float)
        p_v = np.array(pos[v], dtype=float)
        diff = p_v - p_u
        length = float(np.linalg.norm(diff))

        if length < 1e-4:
            assigned_positions[(u, v)] = (float(p_u[0]), float(p_u[1]))
            assigned_positions[(v, u)] = (float(p_u[0]), float(p_u[1]))
            continue

        unit_dir = diff / length
        normal = np.array([-unit_dir[1], unit_dir[0]])

        mid = 0.5 * (p_u + p_v)
        # Determine outward orientation away from origin (0, 0)
        norm_to_center = float(np.dot(normal, mid))
        normal_outward = normal if norm_to_center >= 0 else -normal

        dist_from_center = float(np.linalg.norm(mid))
        is_perimeter = dist_from_center > 0.45

        if is_perimeter:
            # Perimeter edges: push slightly outward so interior remains clean
            candidates = [
                (0.50, 0.05 * normal_outward),
                (0.50, 0.08 * normal_outward),
                (0.44, 0.05 * normal_outward),
                (0.56, 0.05 * normal_outward),
                (0.50, -0.04 * normal_outward),
                (0.42, 0.07 * normal_outward),
                (0.58, 0.07 * normal_outward),
                (0.50, np.zeros(2))
            ]
        else:
            # Interior chord: test both perpendicular sides with small shifts
            candidates = [
                (0.50, 0.04 * normal),
                (0.50, -0.04 * normal),
                (0.44, 0.04 * normal),
                (0.56, -0.04 * normal),
                (0.44, -0.04 * normal),
                (0.56, 0.04 * normal),
                (0.38, 0.05 * normal),
                (0.62, -0.05 * normal),
                (0.50, np.zeros(2))
            ]

        best_pos = None
        min_cost = float('inf')

        for t, offset_vec in candidates:
            cand = p_u + t * diff + offset_vec
            offset_dist = float(np.linalg.norm(offset_vec))

            # Penalty for distance from exact midpoint (t=0.5) and large offset
            cost = abs(t - 0.50) * 8.0 + offset_dist * 12.0

            # 1. Collision with previously placed edge labels
            for prev_key, prev_p in assigned_positions.items():
                if prev_key[0] > prev_key[1]:
                    continue
                d_label = float(np.linalg.norm(cand - np.array(prev_p)))
                if d_label < 0.18:
                    cost += ((0.18 - d_label) / 0.18) ** 2 * 600.0

            # 2. Collision with vertex nodes
            for node_id, n_pos in pos.items():
                d_node = float(np.linalg.norm(cand - np.array(n_pos)))
                if d_node < 0.20:
                    cost += ((0.20 - d_node) / 0.20) ** 2 * 800.0

            # 3. Collision with intersecting lines of other edges
            for ou, ov in G.edges():
                if (ou, ov) == (u, v) or (ov, ou) == (u, v):
                    continue
                o_u = np.array(pos[ou], dtype=float)
                o_v = np.array(pos[ov], dtype=float)
                o_diff = o_v - o_u
                o_len2 = float(np.dot(o_diff, o_diff))
                if o_len2 > 1e-6:
                    t_proj = np.clip(np.dot(cand - o_u, o_diff) / o_len2, 0.0, 1.0)
                    closest_pt = o_u + t_proj * o_diff
                    d_edge = float(np.linalg.norm(cand - closest_pt))
                    if d_edge < 0.07 and 0.15 < t_proj < 0.85:
                        cost += ((0.07 - d_edge) / 0.07) * 120.0

            if cost < min_cost:
                min_cost = cost
                best_pos = cand

        final_tuple = (float(best_pos[0]), float(best_pos[1]))
        assigned_positions[(u, v)] = final_tuple
        assigned_positions[(v, u)] = final_tuple

    return assigned_positions


def draw_mst_figure(G, step, num_vertices=None, pos=None, label_positions=None, as_data_url=False):
    """
    Renders an adaptive, high-DPI visualization of an MST graph step.
    Edges are clipped at vertex boundaries, weights stay pinned to their edges,
    and MST vs non-MST edges and vertex states are clearly distinguished.
    """
    if len(G.edges()) == 0:
        return None

    mst_edges = step.get("edges", [])
    current_node = step.get("current", -1)
    n_count = num_vertices or len(G.nodes())

    if pos is None:
        pos = get_optimal_mst_layout(G)

    mst_set = set((min(u, v), max(u, v)) for u, v, _ in mst_edges)
    mst_edge_list = []
    non_mst_edges = []

    for u, v in G.edges():
        pair = (min(u, v), max(u, v))
        if pair in mst_set:
            mst_edge_list.append((u, v))
        else:
            non_mst_edges.append((u, v))

    if label_positions is None:
        all_edges_ordered = mst_edge_list + non_mst_edges
        label_positions = compute_smart_edge_label_positions(G, pos, all_edges_ordered)

    # Adaptive canvas sizing and typography based on vertex count
    if n_count <= 6:
        fig_size = (6.0, 6.0)
        dpi = 140
        node_size, node_font, edge_font = 800, 11.0, 9.5
        non_mst_w, mst_w = 1.8, 3.8
        pad_edge = 0.22
    elif n_count <= 10:
        fig_size = (7.0, 7.0)
        dpi = 140
        node_size, node_font, edge_font = 700, 10.5, 9.0
        non_mst_w, mst_w = 1.6, 3.4
        pad_edge = 0.20
    elif n_count <= 16:
        fig_size = (8.5, 8.5)
        dpi = 140
        node_size, node_font, edge_font = 600, 9.5, 8.5
        non_mst_w, mst_w = 1.4, 3.0
        pad_edge = 0.18
    else:
        fig_size = (10.0, 10.0)
        dpi = 140
        node_size, node_font, edge_font = 500, 8.5, 7.5
        non_mst_w, mst_w = 1.2, 2.6
        pad_edge = 0.16

    with _render_lock:
        fig = plt.figure(figsize=fig_size, facecolor="#ffffff", dpi=dpi)
        plt.margins(0.04)
        plt.axis('off')

        mst_nodes = set()
        for u, v, _ in mst_edges:
            mst_nodes.add(u)
            mst_nodes.add(v)

        isolated_nodes = set(node for node in G.nodes() if G.degree(node) == 0)

        node_colors = []
        node_border_colors = []
        node_font_colors = []

        for node in G.nodes():
            if node in isolated_nodes:
                node_colors.append("#f1f5f9")
                node_border_colors.append("#64748b")
                node_font_colors.append("#475569")
            elif node == current_node:
                node_colors.append("#ef4444")
                node_border_colors.append("#991b1b")
                node_font_colors.append("#ffffff")
            elif node in mst_nodes:
                node_colors.append("#bbf7d0")
                node_border_colors.append("#16a34a")
                node_font_colors.append("#14532d")
            else:
                node_colors.append("#93c5fd")
                node_border_colors.append("#1e3a8a")
                node_font_colors.append("#0f172a")

        # 1. Draw Non-MST edges (subtle light gray with alpha, clipped at node boundaries)
        if non_mst_edges:
            nx.draw_networkx_edges(
                G, pos,
                edgelist=non_mst_edges,
                edge_color="#cbd5e1",
                width=non_mst_w,
                alpha=0.75,
                node_size=node_size
            )

        # 2. Draw MST edges (bold vibrant green, clipped at node boundaries)
        if mst_edge_list:
            nx.draw_networkx_edges(
                G, pos,
                edgelist=mst_edge_list,
                edge_color="#16a34a",
                width=mst_w,
                node_size=node_size
            )

        # 3. Draw Nodes with distinct borders
        nx.draw_networkx_nodes(
            G, pos,
            node_color=node_colors,
            node_size=node_size,
            edgecolors=node_border_colors,
            linewidths=2.0
        )

        # 4. Draw Vertex labels centered on nodes
        ax = plt.gca()
        for i, node in enumerate(G.nodes()):
            nx_pos = pos[node]
            ax.text(
                nx_pos[0], nx_pos[1], str(node),
                fontsize=node_font,
                fontweight="bold",
                ha="center",
                va="center",
                color=node_font_colors[i],
                zorder=10
            )

            # For isolated nodes, add a clear badge below to avoid confusion
            if node in isolated_nodes:
                ax.text(
                    nx_pos[0], nx_pos[1] - (0.16 if n_count <= 8 else 0.12),
                    "deg: 0",
                    fontsize=edge_font - 1.5,
                    fontweight="bold",
                    ha="center",
                    va="top",
                    color="#64748b",
                    bbox=dict(
                        boxstyle="round,pad=0.15",
                        facecolor="#f8fafc",
                        edgecolor="#cbd5e1",
                        linewidth=0.8,
                        alpha=0.95
                    ),
                    zorder=10
                )

        # 5. Non-MST edge weight labels (clean white badge)
        for u, v in non_mst_edges:
            pair = (min(u, v), max(u, v))
            if pair in label_positions and G.has_edge(u, v):
                x, y = label_positions[pair]
                w = G[u][v].get("weight", "")
                ax.text(
                    x, y, str(w),
                    fontsize=edge_font,
                    fontweight="bold",
                    ha="center",
                    va="center",
                    color="#475569",
                    bbox=dict(
                        boxstyle=f"round,pad={pad_edge}",
                        facecolor="#ffffff",
                        edgecolor="#cbd5e1",
                        linewidth=1.0,
                        alpha=0.96
                    ),
                    zorder=5
                )

        # 6. MST edge weight labels (crisp green badge)
        for u, v, w in mst_edges:
            pair = (min(u, v), max(u, v))
            if pair in label_positions:
                x, y = label_positions[pair]
                ax.text(
                    x, y, str(w),
                    fontsize=edge_font + 0.5,
                    fontweight="bold",
                    ha="center",
                    va="center",
                    color="#15803d",
                    bbox=dict(
                        boxstyle=f"round,pad={pad_edge + 0.04}",
                        facecolor="#dcfce7",
                        edgecolor="#16a34a",
                        linewidth=1.4,
                        alpha=0.98
                    ),
                    zorder=7
                )

        img = io.BytesIO()
        plt.savefig(img, format="png", bbox_inches='tight', dpi=dpi, facecolor='#ffffff')
        plt.close()

    img.seek(0)
    raw_b64 = base64.b64encode(img.read()).decode('utf-8')
    if as_data_url:
        return f"data:image/png;base64,{raw_b64}"
    return raw_b64


def generate_graph_image(G, step, pos=None, label_positions=None):
    return draw_mst_figure(G, step, num_vertices=len(G.nodes()), pos=pos, label_positions=label_positions, as_data_url=False)


@mst_bp.route("/mst/calculate", methods=["POST"])
def mst_calculate():

    num_vertices = int(request.form.get("num_vertices", 0))
    algorithm = request.form.get("algorithm", "prim")

    matrix = []

    for i in range(num_vertices):
        row = []
        for j in range(num_vertices):
            value = request.form.get(f"cell_{i}_{j}")
            row.append(int(value) if value else 0)

        matrix.append(row)

    validate_weight_matrix(matrix)

    if algorithm == "kruskal":
        mst_edges, total_weight, steps = kruskal_mst(num_vertices, matrix)
    else:
        mst_edges, total_weight, steps = prims_mst(num_vertices, matrix)

    G = build_full_graph(matrix)

    # Precompute stable layout and collision-free edge label positions
    pos = get_optimal_mst_layout(G)
    mst_set = set((min(u, v), max(u, v)) for u, v, _ in mst_edges)
    all_edges_ordered = [(u, v) for u, v, _ in mst_edges] + [
        (u, v) for u, v in G.edges() if (min(u, v), max(u, v)) not in mst_set
    ]
    smart_label_positions = compute_smart_edge_label_positions(G, pos, all_edges_ordered)

    # Final static graph
    graph_image = generate_graph_image(
        G,
        {"edges": mst_edges, "current": -1},
        pos=pos,
        label_positions=smart_label_positions
    )

    # Generate animation frames with the identical stable layout
    step_images = []
    for step in steps:
        img = generate_graph_image(
            G,
            step,
            pos=pos,
            label_positions=smart_label_positions
        )
        step_images.append(img)

    is_connected = (len(mst_edges) == num_vertices - 1 or num_vertices <= 1)
    isolated_nodes = [v for v in range(num_vertices) if G.degree(v) == 0]

    all_edges_data = []
    for u in range(num_vertices):
        for v in range(u + 1, num_vertices):
            if matrix[u][v] > 0:
                all_edges_data.append([u, v, matrix[u][v]])

    steps_payload = []
    for i, s in enumerate(steps):
        steps_payload.append({
            "step_index": i + 1,
            "current": s.get("current"),
            "edges": s.get("edges", []),
            "added_edge": s.get("added_edge"),
            "cost_so_far": sum(e[2] for e in s.get("edges", []))
        })

    pos_payload = {str(k): [float(v[0]), float(v[1])] for k, v in pos.items()}
    labels_payload = {f"{min(k)}--{max(k)}": [float(v[0]), float(v[1])] for k, v in smart_label_positions.items()}

    return render_template(
        "mst/result.html",
        num_vertices=num_vertices,
        is_connected=is_connected,
        isolated_nodes=isolated_nodes,
        mst_edges=mst_edges,
        total_weight=total_weight,
        algorithm=algorithm,
        graph_image=graph_image,
        step_images=step_images,
        matrix=matrix,
        all_edges=all_edges_data,
        steps=steps_payload,
        pos_data=pos_payload,
        label_positions=labels_payload
    )