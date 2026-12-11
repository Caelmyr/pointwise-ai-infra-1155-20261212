# 账本归档

`events` 和 `receipts` 分别有各自的递增序号。同一入口的分页把响应里的 `next` 原样填入 `after`。`evidence` 以页位置 `start` 续查，读取的是该批次当前见证。封窗后其选择范围固定。
