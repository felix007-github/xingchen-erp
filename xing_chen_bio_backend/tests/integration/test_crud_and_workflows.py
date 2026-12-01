"""Integration tests covering RBAC, Org/Product/Partner CRUD, DROP_SHIP, merge, and state flows."""

from __future__ import annotations


def test_rbac_user_role_permission_flow(client, auth_headers):
    perm = client.post(
        "/api/v1/auth/permissions",
        headers=auth_headers,
        json={
            "perm_code": "order:write",
            "perm_name": "创建和编辑订单",
            "resource": "order",
            "action": "write",
        },
    ).get_json()["data"]
    role = client.post(
        "/api/v1/auth/roles",
        headers=auth_headers,
        json={"role_code": "sales_rep", "role_name": "销售专员", "data_scope": "SELF"},
    ).get_json()["data"]
    assign_perm = client.post(
        f"/api/v1/auth/roles/{role['id']}/permissions",
        headers=auth_headers,
        json={"ids": [perm["id"]]},
    )
    assert assign_perm.status_code == 200

    emp = client.post(
        "/api/v1/org/employees",
        headers=auth_headers,
        json={"name": "王业务", "phone": "13700137000"},
    ).get_json()["data"]
    user = client.post(
        "/api/v1/auth/users",
        headers=auth_headers,
        json={
            "username": "sales_wang",
            "password": "Password123!",
            "employee_id": emp["id"],
            "data_scope": "SELF",
            "role_ids": [role["id"]],
        },
    ).get_json()["data"]
    assert user["username"] == "sales_wang"

    # Login as the new RBAC user and verify claims
    login = client.post(
        "/api/v1/auth/login",
        json={"company_code": "XC001", "username": "sales_wang", "password": "Password123!"},
    )
    assert login.status_code == 200
    u_data = login.get_json()["data"]["user"]
    assert "sales_rep" in u_data["roles"]
    assert "order:write" in u_data["permissions"]


def test_drop_ship_customer_merge_and_brush_settle(client, auth_headers):
    # Setup shop, supplier, SPU, SKU
    shop = client.post(
        "/api/v1/org/shops",
        headers=auth_headers,
        json={"shop_name": "星辰抖音小店", "platform": "DOUYIN"},
    ).get_json()["data"]
    supplier = client.post(
        "/api/v1/partners/suppliers",
        headers=auth_headers,
        json={"supplier_name": "山东直发原料厂"},
    ).get_json()["data"]
    spu = client.post(
        "/api/v1/products/spus",
        headers=auth_headers,
        json={"product_name": "烟酰胺原料", "cas_no": "98-92-0"},
    ).get_json()["data"]
    sku = client.post(
        "/api/v1/products/skus",
        headers=auth_headers,
        json={"product_id": spu["id"], "package_size": "25kg/桶", "sku_code": "NIA-25KG"},
    ).get_json()["data"]

    # Create two duplicate-like customers & merge c2 -> c1
    c1 = client.post(
        "/api/v1/partners/customers",
        headers=auth_headers,
        json={"customer_name": "上海主客户", "phone": "13600136001"},
    ).get_json()["data"]
    c2 = client.post(
        "/api/v1/partners/customers",
        headers=auth_headers,
        json={"customer_name": "上海重复客户", "phone": "13600136002"},
    ).get_json()["data"]

    # Place order on c2, then merge c2 into c1
    order = client.post(
        "/api/v1/orders",
        headers=auth_headers,
        json={
            "shop_id": shop["id"],
            "customer_id": c2["id"],
            "items": [{"sku_id": sku["id"], "quantity": "1", "unit_price": "2000.00"}],
        },
    ).get_json()["data"]

    merge_resp = client.post(
        "/api/v1/partners/customers/merge",
        headers=auth_headers,
        json={"source_customer_ids": [c2["id"]], "target_customer_id": c1["id"]},
    )
    assert merge_resp.status_code == 200
    assert merge_resp.get_json()["data"]["target_order_count"] == 1

    # DROP_SHIP delivery (no warehouse batch deduction, supplier_id required)
    dn_resp = client.post(
        "/api/v1/fulfillment/deliveries",
        headers=auth_headers,
        json={
            "order_id": order["id"],
            "delivery_type": "DROP_SHIP",
            "supplier_id": supplier["id"],
            "logistics_company": "德邦物流",
            "tracking_no": "DPK99887766",
            "shipping_cost": "80.00",
            "items": [
                {
                    "order_item_id": order["items"][0]["id"],
                    "quantity": "1",
                    "drop_ship_cost_price": "1200.00",
                }
            ],
        },
    )
    assert dn_resp.status_code == 201
    dn = dn_resp.get_json()["data"]
    assert dn["batch_allocations"][0]["batch_id"] is None

    # Sign delivery & finish order
    assert client.patch(f"/api/v1/fulfillment/deliveries/{dn['id']}/sign", headers=auth_headers).status_code == 200
    assert client.patch(f"/api/v1/orders/{order['id']}/finish", headers=auth_headers).status_code == 200

    # Sample order lifecycle
    sample = client.post(
        "/api/v1/fulfillment/samples",
        headers=auth_headers,
        json={
            "shop_id": shop["id"],
            "customer_id": c1["id"],
            "items": [{"sku_id": sku["id"], "quantity": "0.1000"}],
        },
    ).get_json()["data"]
    upd_sample = client.patch(
        f"/api/v1/fulfillment/samples/{sample['id']}/status",
        headers=auth_headers,
        json={"status": "SHIPPED", "logistics_company": "顺丰", "tracking_no": "SF0001"},
    )
    assert upd_sample.status_code == 200
    assert upd_sample.get_json()["data"]["status"] == "SHIPPED"

    # Brush order cost record & settlement
    brush_order = client.post(
        "/api/v1/orders",
        headers=auth_headers,
        json={
            "shop_id": shop["id"],
            "order_type": "BRUSH",
            "items": [{"sku_id": sku["id"], "quantity": "1", "unit_price": "100.00"}],
        },
    ).get_json()["data"]
    cost = client.post(
        "/api/v1/orders/brush-costs",
        headers=auth_headers,
        json={
            "order_id": brush_order["id"],
            "principal_amount": "100.00",
            "commission_amount": "15.00",
            "shipping_cost": "5.00",
        },
    ).get_json()["data"]
    assert cost["total_cost"] == "120.00"
    settled = client.patch(f"/api/v1/orders/brush-costs/{cost['id']}/settle", headers=auth_headers)
    assert settled.status_code == 200
    assert settled.get_json()["data"]["pay_status"] == 1

    # SKU velocity report should include NIA-25KG
    vel = client.get("/api/v1/reports/sku-velocity", headers=auth_headers).get_json()["data"]
    assert len(vel) == 1
    assert vel[0]["sku_code"] == "NIA-25KG"
