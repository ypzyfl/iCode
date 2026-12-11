# 评价接口 mock（`aixcoding/mock/evaluation/`）

模拟内网的用户评价接口 `POST /csas/web/evaluation/add`，用于本地联调终端里的用户评价弹窗
（批次 `user-evaluation`）。仅绑定本机回环地址，只使用标准库。

## 端点

| 方法 | 路径 | 说明 |
|---|---|---|
| `POST` | `/csas/web/evaluation/add` | 接收评价。请求头 `token` 须为登录 mock 签发的凭证 |
| 其它 | — | HTTP 404，`{"success": false, "message": "Mock service not found."}` |

## 应答模式

| 模式 | 应答 | 用途 |
|---|---|---|
| `ok`（默认） | HTTP 200，`{"success": true, "message": "success", "code": 200, "timestamp": ..., "result": {"submitted": true}, "e": null}` | 验证提交成功 |
| `unauthorized` | HTTP 401 | 验证登录失效后的引导 |
| `fail` | HTTP 500，`success: false`，`code: 500` | 验证提交失败后的重试 |

任何模式下，请求头 `token` 不是登录 mock 签发的凭证时都返回 HTTP 401。以独立进程运行且没有挂载
登录 mock 时，任意非空 `token` 都被接受。

## 用法

常用方式是内嵌在组合 mock 里：`python -m aixcoding.mock` 启动的 `model_catalog`（`:7777`，含登录 mock）
已经挂载了本端点，`AIXCODING_ENVIRONMENT=local` 无需额外配置：

```console
uv run python -m aixcoding.mock
AIXCODING_ENVIRONMENT=local uv run aixcoding-cli
```

切换应答模式（直接启动 `model_catalog` 时）：

```console
uv run python aixcoding/mock/model_catalog/server.py --evaluation-mode fail
```

独立进程形态（契约测试和单独调试）：

```console
uv run python aixcoding/mock/evaluation/server.py --port 7779 --mode unauthorized
```

## 联调提示

- 弹窗条件：首次启动只记录时间；之后需要已登录且正常完成 5 轮回答。重置条件的方法是删除
  `~/.chrys/aixcoding-evaluation.json`。
- 日志只记录三个评分字段，不记录评价补充内容。

契约测试：`aixcoding/tests/mock/test_evaluation_server.py`。
