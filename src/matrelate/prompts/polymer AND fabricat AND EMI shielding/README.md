# 聚合物电磁屏蔽材料抽取场景

本目录根据用户提供的五篇 XML 制作输出型少样本示例，不是输入—输出对，也不是五篇文章的完整抽取结果。固定提示词仍由 prompts/en 和 prompts/zh 加载。

## 运行

在项目根目录执行：

```powershell
python example_usage_emi.py --validate-only
python example_usage_emi.py
python example_usage_emi.py --input-dir "D:\papers" --output-dir "D:\results"
python "prompts/polymer AND fabricat AND EMI shielding/validate_examples.py"
```

默认输入为 Elsevier_articles_archive 下的 TS=(polymer AND fabricat AND EMI shielding) 文件夹。
默认输出为项目 outputs/polymer_emi_shielding，日志保存在其 log 子目录。
运行入口直接加载本目录 example_config.py；无需修改电池或钙钛矿入口。
模型供应商、API 配置、节点温度、推理开关、Token 统计及导出复用 example_usage.py。
现有运行器会跳过已存在的论文输出目录；需要重跑时使用新的 --output-dir，避免误以为更新配置会自动更新旧结果。
未在本次配置制作过程中调用模型。

## 四类材料角色

| key | 含义 |
|---|---|
| polymer_matrix | 聚合物基体或纤维骨架，包括基体固化配方 |
| conductive_loss_filler | 导电/电损耗功能相 |
| magnetic_or_dielectric_filler | 磁性或介电功能相 |
| interfacial_or_structural_modifier | 界面、分散或成孔助剂 |

角色不是互斥化学类别。PEDOT 可属于导电相，纤维素可属于基体。
同一个预制杂化填料只保存一个实体及一个主要角色，内部成分放入 constituents。
ZD/BZIF/A@MX 示例按其极化增强的杂化功能归入第三类，不表示它不导电或已证明具有磁性。
固化剂归基体配方；普通溶剂、洗涤试剂和临时过滤/脱模支撑保留在加工流程。
如果测试中保留了外部基底，必须在骨架和工艺中说明，不凭空添加第五类或强行标为聚合物。

## 目标性能

材料实体目标：
- 杨氏模量、玻璃化转变温度：独立材料或基体配方的性质。
- 电导率：输入导电材料的性质。
- 饱和磁化强度、相对介电常数：磁性/介电组分性质。
- 比表面积：填料或框架性质。
- 表面张力：助剂配方/溶液的明确测量值，必须保留溶剂、浓度等条件。

这些是可选目标，不保证每类材料在每篇论文中都有数值。不能用最终复合材料性质填充其单一组成材料。

试样目标：
- 总屏蔽效能 SET。
- 吸收屏蔽效能 SEA。
- 反射屏蔽效能 SER。
- 仅按厚度归一化的屏蔽效能 SET/t（`emi_se_per_thickness`，常见单位 dB/mm、dB/cm）。
- 密度归一化屏蔽效能 SSE = SET/ρ（保留 `specific_shielding_effectiveness`，常见单位 dB·cm³/g）。
- 密度与厚度共同归一化的屏蔽效能 SSE/t = SET/(ρ·t)（保留 `thickness_normalized_specific_shielding_effectiveness`，常见单位 dB·cm²/g）。
- 近场屏蔽效能。
- 成品复合材料电导率。

不默认加入光热、热电、拉伸等所有附加测试，以保持 EMI 场景聚焦。
频率、波段、厚度、加载量、应变和老化条件保留在骨架描述与相应性能名称/工艺中。
SEA/SER 不等于功率吸收率/反射率；负值反射损耗 RL 也不等于 EMI SET。
保留原文报告值，不利用存在矛盾的公式重新推算。

按原文定义、公式及单位区分上述三种归一化指标，不仅凭缩写分类；不由其他测量值计算缺失指标。当前五篇示例来源没有可直接填写的 SET/t 数值，因此示例省略新增字段，已有 SSE/t 示例仍归入原字段。

试样 `processing_params` 包含上游材料制备到最终组装的完整已报告路线。各步骤把尺寸写入对应 `materials` 条目的可选 `size` 字段，用 `state` 区分加工前后；若前后尺寸均有报告，则分别记录材料条目。模具尺寸仍作为工序参数另行标注。未报告的尺寸不补造。尺寸及新增上游工序的原文段落存于 `processing_size_evidence.json`；不同测试分支的试样尺寸不相互套用。

## 示例索引

| 骨架/试样索引 | 论文后缀 | 对象与条件 | 展示的数值 |
|---|---|---|---|
| 0 | ijbiomac.153228 | CMC-5，X 波段平均 | SET 45.3 dB |
| 1 | jmst.2025.08.071 | S8LM9，0% 应变 | SET 110 dB |
| 2 | jmst.2025.08.071 | S8LM9，200% 应变 | SET 92 dB |
| 3 | coco.102766 | EDOT-0.3，第二阶段，K 波段 | SET 32.15 dB |
| 4 | jtice.106633 | 1 wt% E-ZD/BZIF/A@MX，X 波段 | SET 47 dB；SEA 37 dB |
| 5 | compositesa.109673 | 50%MXene-TLCP，冷压，X 波段 | SET 36.7 dB；SSE/t 3495.2 dB cm2/g |
| 6 | compositesa.109673 | 同配方薄膜，四探针测试 | 电导率 732.6 S/m |

6 条材料示例：Fe3O4、Ga–In 液态金属、MWCNT、ZD/BZIF/A@MX、TLCP 微纤维、6-氨基己酸。
Fe3O4 示例使用纯颗粒磁化强度 83.2 emu/g，不是 CMC-5 复合膜的 20.4 emu/g。
Ga–In 示例展示 constituents 与质量比 3:1，不将其推断为实际加入 3 g 和 1 g。

## 证据与限制

source_index.json 保存五份 XML 路径、段落定位、材料匹配、试样配对及已识别的原文矛盾。
CMC-5 的峰值约 46 dB 不与平均值 45.3 dB 混写。
两个 S8LM9 条目是条件分离，不声称制备了两个新的物理试样。
EDOT 第二阶段与 NH3 第三阶段不混用；后者的 Fe3O4 不倒填到前者。
JTICE 的实验段落未明确 EMI 测试是否保留金属基底，示例不自行判定。
MXene-TLCP 蚀刻试剂描述前后冲突；没有自行补 HF 或将 LiCl 改成 LiF。
材料独立上游制备放材料节点，原位成膜/聚合、复合、固化放试样节点。

离线校验覆盖字段、四类角色、材料身份匹配、中英文提示词渲染、引用及性能数值在 XML 中的存在、应变分离、跨测试方法不串值。它不证明所有工艺参数均已穷尽，也不能替代原文科学审阅。
