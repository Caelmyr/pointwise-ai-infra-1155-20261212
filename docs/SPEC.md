# 工作台操作规范

每个 `lab` 是独立的取样批次和试调桶。安装的原液有独立编号与整数库存，批次最高登记 32 支。标定采用同一见证的最高修订为有效行；遮读行覆盖旧修订但不参与标定。权重为正整数，遮读行可用零。`panel` 展示每支原液两路的带权中心、原始有效权重及观察范围。

信号和份额接口使用整数或有理数字符串，例如 `"-2/3"`。两路目标均须精确匹配，工单原液份额均为正且总和等于一。本批固定一个工单，人工配方可以使用一支或两支不同原液。工单列表顺序同时表示泵位连接顺序。台面注液量和每泵实物量只接受整数。`meter` 展示每个泵的累计注量位置、当前尺代和对应的有效刻度间距。

| 操作 | 请求对象 | 输出 |
|---|---|---|
| `register` | `lab`, `name` | 独立批次 |
| `load` | `lab`, `stock`, `quantity` | 原液登记或原登记读取 |
| `inventory` | `lab` | 登记量、余量和实际出料 |
| `ingest` | `lab`, `group`, `slides` | 收件摘要和重试状态 |
| `seal` | `lab` | 封窗，维持既有收件重试 |
| `evidence` | `lab`, 可选 `start`, `limit` | 依原液与见证分页 |
| `panel` | `lab`, 可选 `group` | 按全窗或指定采样盘显示标定 |
| `project` | `lab`, `stock`, `target` | 单原液和目标的逐通道差异 |
| `prepare` | `lab`, `plan`, `target`, `parts` | 绑定当前人工配方 |
| `plan` | `lab`, `plan` | 固定的配方和泵序 |
| `meter` | `lab` | 各泵实时读数与安装尺 |
| `reindex` | `lab`, `version`, `dials` | 用当前版本号提交两把实物尺 |
| `dial-history` | `lab`, `version` | 查询原尺代 |
| `dispense` | `lab`, `plan`, `request`, `volume` | 注液与不可变回执 |
| `receipts` | `lab`, `plan`, 可选 `after`, `limit` | 回执分页 |
| `verify` | `lab` | 配方、台面、历史回执和余量对账 |
| `events` | `lab`, 可选 `after`, `limit` | 按写入次序分页 |
| `traveler` | `lab` | 桶进度、工单和总注量 |

`slides` 每项有 `witness`, `revision`, `stock`, `first`, `second`, `weight`，可选 `active`。`target` 有 `first`, `second`。`parts` 每项有 `stock`, `share`。`dials` 每项有 `socket`, `tick`，原点为零。配方同标本冻结。提同一 `request`、同一体积返回已交回执。成功回执有原配方目标、尺代和每泵的起止、注量及原液编号。HTTP 400 表示输入格式错，404 表示资源缺失，409 表示已知的资格或台面冲突。CLI 同类错误以 JSON 输出到 stderr，退出码为 2。
