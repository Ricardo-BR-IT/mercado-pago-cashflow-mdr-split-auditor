import hmac
import hashlib
from datetime import datetime, timezone
import pytest
from handler import (
    _d,
    validate_cnpj_cpf,
    verify_mp_webhook_hmac,
    ingest_mp_settlement_report,
    calculate_effective_mdr_split,
    reconcile_payout_ledger,
    execute_action,
    handle_webhook,
)


def test_ingest_mp_settlement_report_primary():
    payload = {
        "merchant_id": "MP-BR-99823410",
        "payment_id": "10493829102",
        "payment_method_id": "pix",
        "liberation_schedule": "D+0",
        "transaction_amount": 1250.0,
        "mercadopago_fee": 12.38,
        "net_received_amount": 1237.62,
        "marketplace_split_rate": 0.05,
        "audit_status": "PENDING"
    }
    tenant_ctx = {"tenant_id": "tenant-001"}
    
    result = execute_action("ingest_mp_settlement_report", payload, tenant_ctx)
    
    assert result["action"] == "ingest_mp_settlement_report"
    assert result["merchant_id"] == "MP-BR-99823410"
    assert result["payment_id"] == "10493829102"
    assert result["payment_method_id"] == "pix"
    assert result["liberation_schedule"] == "D+0"
    assert result["transaction_amount"] == 1250.0
    assert result["reported_fee"] == 12.38
    assert result["expected_fee"] == 12.38
    assert result["fee_variance"] == 0.0
    assert result["reported_net"] == 1237.62
    assert result["expected_net"] == 1237.62
    assert result["leakage_detected"] is False
    assert result["sync_status"] == "offline_mode"
    assert "audit_timestamp" in result


def test_secondary_actions_edge_cases():
    tenant_ctx = {"tenant_id": "tenant-002"}

    # Test calculate_effective_mdr_split with credit card D+30
    payload_cc = {
        "transaction_amount": 5000.0,
        "marketplace_split_rate": 0.10,
        "liberation_schedule": "D+30",
        "payment_method_id": "visa"
    }
    res_cc = execute_action("calculate_effective_mdr_split", payload_cc, tenant_ctx)
    assert res_cc["action"] == "calculate_effective_mdr_split"
    assert res_cc["transaction_amount"] == 5000.0
    assert res_cc["applied_mdr_rate"] == 0.0299
    assert res_cc["total_mdr_fee"] == 149.50
    assert res_cc["net_after_mdr"] == 4850.50
    assert res_cc["marketplace"]["gross_commission"] == 500.00
    assert res_cc["marketplace"]["net_payout"] == 350.50
    assert res_cc["vendor"]["net_payout"] == 4350.50

    # Test reconcile_payout_ledger with discrepancy
    payload_recon = {
        "merchant_id": "MP-BR-REV-01",
        "ledger_entries": [
            {"id": "LEDG-100", "expected": 1000.00, "settled": 990.00},
            {"id": "LEDG-101", "expected": 500.00, "settled": 500.00}
        ]
    }
    res_recon = execute_action("reconcile_payout_ledger", payload_recon, tenant_ctx)
    assert res_recon["action"] == "reconcile_payout_ledger"
    assert res_recon["total_entries_audited"] == 2
    assert res_recon["net_ledger_variance"] == -10.00
    assert res_recon["reconciliation_status"] == "MANUAL_REVIEW_REQUIRED"
    assert res_recon["entries"][0]["status"] == "DISCREPANCY"
    assert res_recon["entries"][1]["status"] == "RECONCILED"


def test_handle_webhook_integration():
    payload = {
        "merchant_id": "MP-BR-99823410",
        "payment_id": "987654321",
        "payment_method_id": "pix",
        "transaction_amount": 300.0,
        "mercadopago_fee": 2.97,
        "net_received_amount": 297.03
    }
    tenant_ctx = {"tenant_id": "tenant-webhook-xyz"}

    webhook_res = handle_webhook("payment.created", payload, tenant_ctx)

    assert webhook_res["handled"] is True
    assert webhook_res["event_type"] == "payment.created"
    assert webhook_res["action_triggered"] == "ingest_mp_settlement_report"
    assert webhook_res["tenant_id"] == "tenant-webhook-xyz"
    assert webhook_res["result"]["payment_id"] == "987654321"
    assert webhook_res["result"]["expected_fee"] == 2.97
    assert "processed_at" in webhook_res


def test_boundary_zero_invalid_resilience():
    tenant_ctx = {"tenant_id": "tenant-resilient"}

    # Zero transaction amount
    zero_payload = {
        "transaction_amount": 0.0,
        "mercadopago_fee": 0.0,
        "net_received_amount": 0.0,
        "payment_method_id": "pix",
        "liberation_schedule": "D+0"
    }
    res_zero = ingest_mp_settlement_report(zero_payload, tenant_ctx)
    assert res_zero["transaction_amount"] == 0.0
    assert res_zero["expected_fee"] == 0.0
    assert res_zero["leakage_detected"] is False

    # Invalid liberation schedule fallback behavior
    invalid_sch_payload = {
        "transaction_amount": 1000.0,
        "liberation_schedule": "INVALID_SCHEDULE",
        "payment_method_id": "mastercard",
        "mercadopago_fee": 49.80,
        "net_received_amount": 950.20
    }
    res_inv = ingest_mp_settlement_report(invalid_sch_payload, tenant_ctx)
    assert res_inv["liberation_schedule"] == "D+0"
    assert res_inv["expected_fee"] == 49.80

    # Invalid execute_action payload types raising ValueError
    with pytest.raises(ValueError):
        execute_action("ingest_mp_settlement_report", "not-a-dict", tenant_ctx)

    with pytest.raises(ValueError):
        execute_action("ingest_mp_settlement_report", {}, "not-a-dict")

    # Document validation helpers (CPF / CNPJ)
    assert validate_cnpj_cpf("11111111111") is False
    assert verify_mp_webhook_hmac(b"body", "", "secret") is False