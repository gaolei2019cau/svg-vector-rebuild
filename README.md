# SVG 矢量重构（svg-vector-rebuild）

把位图、截图、机制图、流程图、信息图拆解为**原生 SVG 对象**重排，文字保持可编辑真字体，杜绝「整图封装 `<image>`」和「自动描摹把文字转路径」式伪矢量。

## 核心能力

| 能力 | 说明 |
|---|---|
| 三档产物分级 | 明确区分**纯矢量 / 混合矢量 / 伪矢量**，交付时如实声明，禁止把封装或描摹冒充真矢量 |
| 真字体度量 | 用 Pillow 按真实字体文件实测字宽，同一 `<text>` 内用 `<tspan>` 混排斜体基因名与正体符号，基线对齐 |
| 几何代码直画 | 框、胶囊、箭头、太阳、六边形等一律 SVG 原生标签绘制，不从位图裁剪；仅复杂写实插画羽化嵌入 |
| 自动碰撞审计 | 文本框重叠、画布越界、文字压节点框三项断言，不通过即报错，绝不带病导出 |
| 自包含导出 | base64 内嵌插画的独立 SVG；Edge 无头导出精确 2x PNG 与无边距矢量 PDF |
| 矢量真实性核验 | 统计 `<text>` / `<shape>` / `<image>` 数量并拦截假矢量，仅检查文本节点禁词 |
| 进化闭环 | `evolution_log.md` 记录用户偏好与否决原因，稳定结论升级进 `SKILL.md` 与 `scripts/`，代码改动须过 `selftest.py` |

## 安装与跨 Agent 兼容

本技能遵循 **Agent Skills 开放标准**（`SKILL.md` + YAML frontmatter `name`/`description`），一份目录即可被国内外主流 Agent 直接发现，无需针对单个宿主改造。把整个 `svg-vector-rebuild/` 目录复制到对应技能目录，然后**新开会话**即可自动加载。

| Agent / 宿主 | 用户级（全局） | 项目级 |
|---|---|---|
| WorkBuddy | `~/.workbuddy/skills/` | `.workbuddy/skills/` |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| OpenAI Codex CLI | `~/.codex/skills/` | `.codex/skills/` |
| Google Antigravity（反重力） | `~/.gemini/config/skills/`（旧版 `~/.gemini/antigravity/skills/`） | `.agent/skills/` |
| DeepSeek Harness（DSH） | `~/.dsh/skills/`（或 `$DSH_HOME/skills/`） | `.dsh/skills/`、`.agents/skills/` |
| 豆包（Doubao） | 技能市场导入 ZIP（压缩包根目录直接含 `SKILL.md`）；桌面版亦可用 `%LOCALAPPDATA%/Doubao/User Data/Default/.doubao/agent_mode/workspace/.user_skills/` | 插件包内 `skills/<name>/SKILL.md` |
| 千问 Qwen Code | `~/.qwen/skills/` | `.qwen/skills/` |
| GLM / ZCode | `~/.zcode/skills/` 或 `~/.agents/skills/` | `.zcode/skills/` 或 `.agents/skills/` |
| Cursor | `~/.cursor/skills/` | `.cursor/skills/` |
| Gemini CLI | `~/.gemini/skills/` | `.gemini/skills/` |
| GitHub Copilot | `~/.copilot/skills/` | `.github/skills/` |
| Trae / CodeBuddy | `~/.trae/skills/`（CN `~/.trae-cn/skills/`）、`~/.codebuddy/skills/` | `.trae/skills/`、`.codebuddy/skills/` |
| 通用兜底（多宿主共用） | `~/.agents/skills/` | `.agents/skills/` |

说明：
- 部分宿主（Antigravity、OpenCode、DeepSeek Harness）要求 frontmatter 必须含 `name:`，本技能已满足；目录名须与 `name`（`svg-vector-rebuild`）一致。
- 同一技能不要在用户级与项目级同时留副本，项目级优先级更高，旧副本会掩盖新版。
- 也可通过 SkillHub 安装（上架后）：`skillhub install svg-vector-rebuild`；或使用 `npx skills` / `openskills` 等通用技能安装器指向本仓库（具体参数以对应工具文档为准）。

## 快速使用

```python
import sys
sys.path.insert(0, "scripts")
from svg_rebuild_lib import SvgCanvas, extract_feather, render_svg, verify_vector_integrity

c = SvgCanvas(2000, 1196)
c.rect(36, 20, 1928, 530, 24, "#E8F6FF")
c.rich(250, 65, [("GENE_X", True, 28, "#6C3483"), (" active", False, 28, "#6C3483")], tag="cap")
c.arrow_h(362, 512, 284, "#7D3C98")
c.save("Figure_v4.svg")                       # 内置碰撞/边界审计
render_svg("Figure_v4.svg", "Figure_v4", scale=2)
info = verify_vector_integrity("Figure_v4.svg", allow_images=0, min_texts=1)
print(info)  # {'kind': 'pure_vector', 'is_pure_vector': True, ...}
```

完整可运行标杆：`examples/dual_panel_toggle_v4.py`（需自备 `input/source.png`）；参数表与踩坑对照：`references/spec_and_lessons.md`。

## 三档产物定义

| 档位 | 结构 | 交付口径 |
|---|---|---|
| 纯矢量 Pure Vector | 原生 `<text>` + 几何对象，`<image>` = 0 | 可称「100% 纯矢量，文字和图形均可编辑」 |
| 混合矢量 Mixed Vector | 文字/框/箭头为真矢量，仅复杂写实插画羽化嵌入 | 必须说明「文字与图形是真矢量、插画为内嵌高清位图」 |
| 伪矢量（禁用） | 整张位图塞进 `<image>`，或文字被描成 `<path>` | 严禁当作真矢量交付 |

## 禁用做法

1. 整张位图包进 `<image>` 改后缀 `.svg`。
2. 用 vtracer 等自动描摹把文字转轮廓后宣称「文字可编辑」。
3. 从位图裁剪太阳、箭头、胶囊等几何元素拼进 SVG。
4. 下排元素混用硬编码绝对 Y 与 `DY` 偏移。
5. 覆盖用户要求保留的旧版本，或删掉被否决版本不留备份。
6. 仅靠结构断言交付，不做全图与局部放大目检。

## 自检

```bash
python scripts/selftest.py
```

覆盖羽化像素保真、混合/纯矢量核验、碰撞检测拦截、Edge 2x PNG 与 PDF 渲染。

## 目录

```
SKILL.md                          技能规范与 7 步 SOP、进化闭环
evolution_log.md                  用户偏好与否决原因记录
references/spec_and_lessons.md    标杆参数表与 L1–L10 踩坑对策
examples/dual_panel_toggle_v4.py  双面板对照标杆脚本
scripts/svg_rebuild_lib.py        核心库：SvgCanvas / 导出 / 核验
scripts/selftest.py               回归自检
```

## License

MIT
