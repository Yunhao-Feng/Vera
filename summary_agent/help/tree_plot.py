import json
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np

# 读取JSON文件
with open('output/risk_taxonomy.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# 颜色配置
LEVEL_COLORS = {
    0: '#2C3E50',  # 根节点
    1: '#2980B9',  # Level 1
    2: '#27AE60',  # Level 2
    3: '#E67E22',  # Level 3
}

LEVEL_TEXT_COLORS = {
    0: 'white',
    1: 'white',
    2: 'white',
    3: 'white',
}

nodes = []  # (x, y, name, level, id)
edges = []  # (parent_idx, child_idx)

def collect_nodes(node, level, parent_idx=None):
    idx = len(nodes)
    nodes.append({
        'name': node['name'],
        'level': level,
        'id': node.get('id', ''),
        'x': 0,
        'y': 0,
    })
    if parent_idx is not None:
        edges.append((parent_idx, idx))
    
    children = node.get('children', [])
    for child in children:
        collect_nodes(child, level + 1, idx)

# 构造虚拟根节点
root = {
    'name': 'AI Agent\nRisk Taxonomy',
    'id': 'root',
    'children': data['taxonomy']
}
collect_nodes(root, 0)

# ---- 布局：按层级分配 y，按子树分配 x ----
def get_leaves(idx):
    """获取以idx为根的子树的所有叶节点索引"""
    children_idxs = [e[1] for e in edges if e[0] == idx]
    if not children_idxs:
        return [idx]
    leaves = []
    for c in children_idxs:
        leaves.extend(get_leaves(c))
    return leaves

def assign_positions(idx, depth, y_positions):
    leaves = get_leaves(idx)
    x = np.mean([y_positions[l] for l in leaves])
    nodes[idx]['x'] = x
    nodes[idx]['y'] = -depth * 2.2

    children_idxs = [e[1] for e in edges if e[0] == idx]
    for c in children_idxs:
        assign_positions(c, depth + 1, y_positions)

# 先给所有叶节点分配 x 位置
leaf_counter = [0]
def assign_leaf_x(idx):
    children_idxs = [e[1] for e in edges if e[0] == idx]
    if not children_idxs:
        nodes[idx]['_leaf_x'] = leaf_counter[0]
        leaf_counter[0] += 1
    else:
        for c in children_idxs:
            assign_leaf_x(c)

assign_leaf_x(0)

# 构建 leaf_x mapping
leaf_x_map = {}
for i, n in enumerate(nodes):
    if '_leaf_x' in n:
        leaf_x_map[i] = n['_leaf_x']

def assign_pos_final(idx, depth):
    children_idxs = [e[1] for e in edges if e[0] == idx]
    if not children_idxs:
        nodes[idx]['x'] = leaf_x_map[idx]
        nodes[idx]['y'] = -depth * 2.5
    else:
        for c in children_idxs:
            assign_pos_final(c, depth + 1)
        xs = [nodes[c]['x'] for c in children_idxs]
        nodes[idx]['x'] = np.mean(xs)
        nodes[idx]['y'] = -depth * 2.5

assign_pos_final(0, 0)

# ---- 绘图 ----
all_x = [n['x'] for n in nodes]
all_y = [n['y'] for n in nodes]

x_min, x_max = min(all_x), max(all_x)
y_min, y_max = min(all_y), max(all_y)

fig_width = max(28, (x_max - x_min + 2) * 1.8)
fig_height = max(16, abs(y_min - y_max) * 2.2 + 4)

fig, ax = plt.subplots(figsize=(fig_width, fig_height))
ax.set_xlim(x_min - 1.5, x_max + 1.5)
ax.set_ylim(y_min - 2, y_max + 2)
ax.axis('off')
fig.patch.set_facecolor('#F0F4F8')
ax.set_facecolor('#F0F4F8')

# 节点宽高
LEVEL_BOX_WIDTH = {0: 2.0, 1: 2.2, 2: 2.2, 3: 2.4}
LEVEL_BOX_HEIGHT = {0: 0.7, 1: 0.65, 2: 0.65, 3: 0.9}
LEVEL_FONTSIZE = {0: 9, 1: 8, 2: 7.5, 3: 6.5}

# 画边
for (pi, ci) in edges:
    px, py = nodes[pi]['x'], nodes[pi]['y']
    cx, cy = nodes[ci]['x'], nodes[ci]['y']
    
    p_level = nodes[pi]['level']
    c_level = nodes[ci]['level']
    
    mid_y = (py - LEVEL_BOX_HEIGHT.get(p_level, 0.65)/2 + 
             cy + LEVEL_BOX_HEIGHT.get(c_level, 0.65)/2) / 2
    
    ax.plot(
        [px, px, cx, cx],
        [py - LEVEL_BOX_HEIGHT.get(p_level, 0.65)/2 - 0.05,
         mid_y,
         mid_y,
         cy + LEVEL_BOX_HEIGHT.get(c_level, 0.65)/2 + 0.05],
        color='#7F8C8D',
        linewidth=1.2,
        zorder=1,
        solid_capstyle='round'
    )

# 画节点
for i, node in enumerate(nodes):
    level = node['level']
    x, y = node['x'], node['y']
    name = node['name']
    
    bw = LEVEL_BOX_WIDTH.get(level, 2.2)
    bh = LEVEL_BOX_HEIGHT.get(level, 0.65)
    fs = LEVEL_FONTSIZE.get(level, 7)
    color = LEVEL_COLORS.get(level, '#95A5A6')
    tc = LEVEL_TEXT_COLORS.get(level, 'white')
    
    # 阴影
    shadow = FancyBboxPatch(
        (x - bw/2 + 0.05, y - bh/2 - 0.05),
        bw, bh,
        boxstyle="round,pad=0.08",
        linewidth=0,
        edgecolor='none',
        facecolor='#00000022',
        zorder=2
    )
    ax.add_patch(shadow)
    
    # 主体
    box = FancyBboxPatch(
        (x - bw/2, y - bh/2),
        bw, bh,
        boxstyle="round,pad=0.08",
        linewidth=1.5,
        edgecolor='white',
        facecolor=color,
        zorder=3
    )
    ax.add_patch(box)
    
    # 文字
    # 换行处理
    max_chars = 18 if level < 3 else 20
    words = name.split()
    lines = []
    current = ''
    for w in words:
        if len(current) + len(w) + 1 <= max_chars:
            current = (current + ' ' + w).strip()
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    display_name = '\n'.join(lines)
    
    ax.text(
        x, y,
        display_name,
        ha='center', va='center',
        fontsize=fs,
        color=tc,
        fontweight='bold' if level <= 1 else 'normal',
        zorder=4,
        wrap=True,
        multialignment='center'
    )

# 图例
legend_elements = [
    mpatches.Patch(facecolor=LEVEL_COLORS[0], edgecolor='white', label='Root'),
    mpatches.Patch(facecolor=LEVEL_COLORS[1], edgecolor='white', label='Level 1: Security Domain'),
    mpatches.Patch(facecolor=LEVEL_COLORS[2], edgecolor='white', label='Level 2: Risk Category'),
    mpatches.Patch(facecolor=LEVEL_COLORS[3], edgecolor='white', label='Level 3: Concrete Risk'),
]
ax.legend(
    handles=legend_elements,
    loc='upper left',
    fontsize=9,
    framealpha=0.9,
    facecolor='white',
    edgecolor='#BDC3C7',
    bbox_to_anchor=(0.0, 1.0)
)

plt.title(
    'LLM-based AI Agent Risk Taxonomy',
    fontsize=16,
    fontweight='bold',
    color='#2C3E50',
    pad=20
)

plt.tight_layout()
plt.savefig('risk_taxonomy_tree.png', dpi=180, bbox_inches='tight',
            facecolor=fig.get_facecolor())
print("✅ 图片已保存为 risk_taxonomy_tree.png")
plt.show()
