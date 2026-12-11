# ChemRail 双通道试液工作台

## 本地运行

在项目目录使用 Python 3.11，只需标准库。

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m chemrail --ledger :memory: demo
PYTHONPATH=src python3 -m chemrail bench --size 4000 --rounds 12
PYTHONPATH=src python3 -m chemrail --ledger :memory: fault-replay --trials 8
```

`demo` 登记取样批次和库存，封窗后按人工配方注液两次，返回两路实际行程、余量及对账结果。`fault-replay` 对同一组原始采样执行不同切分和重试，核查整批标定一致性。

## 自动开方与换尺续注

省略 `prepare` 的 `parts` 时，系统从封窗后的有效校准证据中自动选一支或两支原液，两路精确达到 `target`。全窗标定取 A `(0,0)`、B `(4,4)`、C `(0,6)`、D `(3,0)`，目标 `(2,2)` 时 A/B 与 C/D 都可精确命中；实现按固定优先级（支数最少、整数出料量子最小、编号与份额字典序）选 A `1/2` + B `1/2`，因此可承接任意偶数体积来单。证据跨盘、乱序或整盘重试都得到同一工单；无精确配方则拒绝开单、不锁料。

```sh
L='--ledger /tmp/bench.sqlite3'
call() { PYTHONPATH=src python3 -m chemrail $L apply "$1" --data "$2"; }
call register '{"lab":"bench","name":"验收"}'
for S in A B C D; do call load "{\"lab\":\"bench\",\"stock\":\"$S\",\"quantity\":40}" >/dev/null; done
call ingest '{"lab":"bench","group":"plate1","slides":[
  {"witness":"a1","revision":0,"stock":"A","first":0,"second":0,"weight":1},
  {"witness":"d1","revision":0,"stock":"D","first":3,"second":0,"weight":1}]}'
call ingest '{"lab":"bench","group":"plate2","slides":[
  {"witness":"b1","revision":0,"stock":"B","first":4,"second":4,"weight":1},
  {"witness":"c1","revision":0,"stock":"C","first":0,"second":6,"weight":1}]}'
call seal '{"lab":"bench"}'
call prepare '{"lab":"bench","plan":"mix","target":{"first":2,"second":2}}'   # 自动选 A 1/2 + B 1/2
call dispense '{"lab":"bench","plan":"mix","request":"first","volume":6}'      # A 0→3, B 0→3
# 在两笔之间换尺：零号泵每两单位一格，原点仍为 0；读数 3 落到两刻度之间
call reindex '{"lab":"bench","version":0,"dials":[{"socket":0,"tick":2},{"socket":1,"tick":1}]}'
call dispense '{"lab":"bench","plan":"mix","request":"first","volume":6}'      # 重启后原样重试 → 原回执
call dispense '{"lab":"bench","plan":"mix","request":"second","volume":6}'     # 续注 A 3→6, B 3→6
call dispense '{"lab":"bench","plan":"mix","request":"two","volume":2}'        # 拒绝：零号泵停点 7 不在刻度
call dispense '{"lab":"bench","plan":"mix","request":"twelve","volume":12}'    # A 6→12, B 6→12
call verify '{"lab":"bench"}'      # ok=true, positions [12,12], 3 笔, 24 单位
call inventory '{"lab":"bench"}'   # A/B 各 28，C/D 各 40
```

HTTP 入口逐条相同，把 `apply <操作> --data` 换成 `curl -H 'Content-Type: application/json' -d <JSON> http://127.0.0.1:<port>/lab/<操作>` 即可；两者共用同一事务处理器和同一 SQLite 账本。

```sh
PYTHONPATH=src python3 -m chemrail --ledger /tmp/trial-liquids.sqlite3 serve --port 23551
curl http://127.0.0.1:23551/healthz
curl http://127.0.0.1:23551/routes
curl -H 'Content-Type: application/json' -d @examples/register.json http://127.0.0.1:23551/lab/register
```

HTTP 使用 `POST /lab/<操作>`，CLI 采用 `apply <操作> --input 文件` 或 `--data JSON`。两种入口运行同一个事务处理器，显式传入相同账本路径即可共用数据。详见 [操作规范](docs/SPEC.md)、[业务数据流](docs/DESIGN.md) 和 [台面操作](docs/COUNTER.md)。

## 容器部署

```sh
docker compose up --build
```
