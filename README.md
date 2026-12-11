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
