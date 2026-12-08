# Mercado Pago Cashflow & MDR Split Auditor (MERCADOPAGO)

Automatically reconciles Mercado Pago API v1 settlement reports against marketplace split payouts, factoring in D+0, D+14, and D+30 liberation rates, PIX MDR (0.99%), and credit card MDR tier variances to eliminate invisible cashflow leakage.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/mercadopago/mercado-pago-cashflow-mdr-split-auditor
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/mercadopago/mercado-pago-cashflow-mdr-split-auditor/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/mercadopago/mercado-pago-cashflow-mdr-split-auditor`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/mercado-pago-cashflow-mdr-split-auditor/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
