# Приклади curl

```bash
curl http://127.0.0.1:8765/status
```

```bash
curl -X POST http://127.0.0.1:8765/set \
  -H 'Content-Type: application/json' \
  -d '{"amps": 10}'
```

```bash
curl -X POST http://127.0.0.1:8765/stop
```
