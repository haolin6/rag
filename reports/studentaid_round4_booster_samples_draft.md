# Studentaid Round4 Booster 样本草案

## 目标

针对 round3 held-out 仍然暴露的问题，继续补一轮更聚焦的 `studentaid` booster：

- 修“最早/最晚、不是……但仍然……”这类方向性关系
- 修“主结论说了，但次级关键信息漏掉了”这类完整性问题

## 样本规模

- 总样本数：`16`
- completion_precision: `8`
- directionality_precision: `8`

## 输出文件

- booster 文件：`data\processed\sft\sft_grounded_doc2dial_studentaid_round4_booster_messages_v1.jsonl`
- 合并训练文件：`data\processed\sft\sft_grounded_doc2dial_studentaid_messages_with_negatives_and_boosters_round4_v1.jsonl`

## 设计原则

- 不把 held-out 题原封不动混回训练集
- 专门围绕 directionality 和 completion 两类问题补“兄弟样本”
- 每条仍保持 grounded，只基于知识片段组织回答
- 每条都直接导出为 `messages` 训练格式

## 样本清单

### DACA联邦不适用但仍有其他来源

- `id`: `studentaid_round4_boost_v1_001`
- `booster_type`: `directionality_precision`
- `doc_id`: `Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0`
- `failure_target`: `fix_not_but_still_relation`
- 用户问题：`那是不是联邦这条路不行，但我仍然可以看看学校资助或私人奖学金？`
- 目标回答：`是的。根据当前知识片段，DACA受益人不符合联邦学生资助申请资格，但您仍可能符合州政府资助、院校资助或私人奖学金的申请条件。`

### DACA不是完全没有渠道

- `id`: `studentaid_round4_boost_v1_002`
- `booster_type`: `directionality_precision`
- `doc_id`: `Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0`
- `failure_target`: `fix_not_but_still_relation`
- 用户问题：`如果我是DACA受益人，是不是就完全没有任何资助渠道了？`
- 目标回答：`不是。根据当前知识片段，DACA受益人不符合联邦学生资助申请资格，但仍可能申请州政府资助、院校资助或私人奖学金，并可咨询学校财务援助办公室获取更多信息。`

### 助学金最早教材最晚

- `id`: `studentaid_round4_boost_v1_003`
- `booster_type`: `directionality_precision`
- `doc_id`: `Receiving Financial Aid | Federal Student Aid#1_0`
- `failure_target`: `fix_earliest_latest_relation`
- 用户问题：`如果我符合条件，钱最早什么时候可能发下来？学校最晚又要在什么时候保证我能拿到教材？`
- 目标回答：`根据当前知识片段，如果您符合条件，助学金最早可能在学期开始前10天发放；学校必须确保您在学期第七天前获得教材和学习用品。`

### 教材最晚发放最早反向提问

- `id`: `studentaid_round4_boost_v1_004`
- `booster_type`: `directionality_precision`
- `doc_id`: `Receiving Financial Aid | Federal Student Aid#1_0`
- `failure_target`: `fix_earliest_latest_relation`
- 用户问题：`学校最迟要在什么时候让我拿到教材？如果条件满足，助学金最早又能在什么时候发放？`
- 目标回答：`根据当前知识片段，学校最迟应在学期第七天前确保您拿到教材和学习用品；如果条件满足，助学金最早可能在学期开始前10天发放。`

### 非美国公民并非一定没资格

- `id`: `studentaid_round4_boost_v1_005`
- `booster_type`: `directionality_precision`
- `doc_id`: `Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0`
- `failure_target`: `fix_not_always_relation`
- 用户问题：`那是不是只要不是美国公民，就肯定不能申请联邦学生资助？`
- 目标回答：`不是。根据当前知识片段，许多非美国公民仍然可以申请联邦学生资助，因此不能因为不是公民就直接认定没有资格。`

### 合并后并非不能走按收入还款

- `id`: `studentaid_round4_boost_v1_006`
- `booster_type`: `directionality_precision`
- `doc_id`: `Income-Driven Repayment Plans | Federal Student Aid#1_0`
- `failure_target`: `fix_not_always_relation`
- 用户问题：`那是不是一做合并，就反而不能走按收入还款了？`
- 目标回答：`不是。根据当前知识片段，把相关贷款合并为直接合并贷款后，可以在按收入还款计划下偿还；具体可用的计划可能是REPAYE、PAYE或ICR，取决于贷款类型。`

### 特殊教育仍可能17500

- `id`: `studentaid_round4_boost_v1_007`
- `booster_type`: `directionality_precision`
- `doc_id`: `Teacher Loan Forgiveness | Federal Student Aid#1_0`
- `failure_target`: `fix_not_but_still_relation`
- 用户问题：`那如果我不是高中数学或科学老师，但我是为残障儿童提供服务的特殊教育教师，仍然可能对应17,500美元这一档吗？`
- 目标回答：`是的。根据当前知识片段，除了高中数学或科学课程的全职合格教师外，主要职责是为有残疾儿童提供特殊教育服务的小学或中学特殊教育教师，也可能对应最高17,500美元这一档。`

### TPD减免可免除TEACH义务

- `id`: `studentaid_round4_boost_v1_008`
- `booster_type`: `directionality_precision`
- `doc_id`: `Total and Permanent Disability Discharge | Federal Student Aid#1_0`
- `failure_target`: `fix_not_still_relation`
- 用户问题：`如果我符合TPD减免条件，是不是仍然必须继续完成TEACH奖学金的服务义务？`
- 目标回答：`不是。根据当前知识片段，如果您符合TPD减免条件，TPD减免可以免除您完成TEACH奖学金服务义务。`

### TPD材料对象流程完整回答

- `id`: `studentaid_round4_boost_v1_009`
- `booster_type`: `completion_precision`
- `doc_id`: `Total and Permanent Disability Discharge | Federal Student Aid#1_0`
- `failure_target`: `complete_process_answer`
- 用户问题：`那我正式申请时，需要做哪几件事？`
- 目标回答：`根据当前知识片段，您需要填写并提交TPD减免申请，提供证明您符合完全且永久残疾认定标准的材料，并将这些材料提交给Nelnet。`

### 家长PLUS困难处理完整链路

- `id`: `studentaid_round4_boost_v1_010`
- `booster_type`: `completion_precision`
- `doc_id`: `Parent PLUS Loans | Federal Student Aid#1_0`
- `failure_target`: `complete_process_answer`
- 用户问题：`那我接下来应该怎么处理，别只说第一步，后面通常会谈哪些方案？`
- 目标回答：`根据当前知识片段，第一步应立即联系您的贷款服务机构。联系后可以了解维持贷款良好状态的可行方案，例如调整还款计划，或申请延期还款、宽限期，以暂时暂停或减少贷款还款。`

### 家长PLUS额度与决定者完整说全

- `id`: `studentaid_round4_boost_v1_011`
- `booster_type`: `completion_precision`
- `doc_id`: `Parent PLUS Loans | Federal Student Aid#1_0`
- `failure_target`: `complete_formula_and_owner`
- 用户问题：`你把额度怎么算和这个费用由谁决定，一次说完整。`
- 目标回答：`根据当前知识片段，家长PLUS贷款额度是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额，而学生费用由学校确定。`

### DACA替代资助与咨询建议一起答

- `id`: `studentaid_round4_boost_v1_012`
- `booster_type`: `completion_precision`
- `doc_id`: `Eligibility for Non-U.S. Citizens | Federal Student Aid#1_0`
- `failure_target`: `complete_main_and_followup`
- 用户问题：`那除了告诉我联邦不适用之外，也把我接下来还能看的方向一起说全。`
- 目标回答：`根据当前知识片段，DACA受益人不符合联邦学生资助申请资格；但您仍可能申请州政府资助、院校资助或私人奖学金，并建议咨询所在学院或职业学校的财务援助办公室获取更多信息。`

### 教师17500类别与额度一起答

- `id`: `studentaid_round4_boost_v1_013`
- `booster_type`: `completion_precision`
- `doc_id`: `Teacher Loan Forgiveness | Federal Student Aid#1_0`
- `failure_target`: `complete_category_and_amount`
- 用户问题：`别只告诉我岗位，也把金额一起说上。`
- 目标回答：`根据当前知识片段，可能对应最高17,500美元减免的包括高中阶段数学或科学课程的全职合格教师，以及以为有残疾儿童提供特殊教育服务为主要职责的小学或中学特殊教育教师。`

### 按收入还款计划与决定因素一起答

- `id`: `studentaid_round4_boost_v1_014`
- `booster_type`: `completion_precision`
- `doc_id`: `Income-Driven Repayment Plans | Federal Student Aid#1_0`
- `failure_target`: `complete_options_and_condition`
- 用户问题：`把我合并后能走哪些按收入还款计划，以及决定因素，一次说完整。`
- 目标回答：`根据当前知识片段，把相关贷款合并为直接合并贷款后，可以在按收入还款计划下偿还；可能适用的计划包括REPAYE、PAYE或ICR，具体取决于您合并后的贷款类型。`

### 教材保障与助学金发放完整回答

- `id`: `studentaid_round4_boost_v1_015`
- `booster_type`: `completion_precision`
- `doc_id`: `Receiving Financial Aid | Federal Student Aid#1_0`
- `failure_target`: `complete_two_part_answer`
- 用户问题：`请把教材和助学金这两件事都说完整，不要只说一半。`
- 目标回答：`根据当前知识片段，学校必须确保您在学期第七天前获得教材和学习用品；如果您符合条件，助学金最早可能在学期开始前10天发放。`

### TPD减免结果覆盖贷款和TEACH义务

- `id`: `studentaid_round4_boost_v1_016`
- `booster_type`: `completion_precision`
- `doc_id`: `Total and Permanent Disability Discharge | Federal Student Aid#1_0`
- `failure_target`: `complete_scope_answer`
- 用户问题：`别只说贷款，也把TEACH那部分一起说全。`
- 目标回答：`根据当前知识片段，如果您符合TPD减免条件，TPD减免可以免除您偿还相关联邦学生贷款的义务，也可以免除您完成TEACH奖学金服务义务。`

## 合并后训练集

- 原训练集（到 round3 为止）：`208`
- 本次 booster：`16`
- 合并后总样本：`224`

## 下一步建议

1. 直接用这份合并集跑 `studentaid` 第四轮 LoRA。
2. 训练后固定用 held-out v1 比较 `round3 / round4` 的变化。
3. 如果多片段方向性和完整性都更稳，再考虑扩第二个 domain。
