def get_mock_events() -> list[dict]:
    return [
        {
            "id": "ifood-order-mock-001",
            "reference": "MOCK-ORDER-001",
            "createdAt": "2026-04-29T12:00:00Z",
            "orderStatus": "PLACED",
            "order": {
                "id": "ifood-order-mock-001",
                "status": "PLACED",
                "total": {
                    "grossValue": "45.90",
                    "commission": "7.80",
                    "platformDiscount": "0",
                    "storeDiscount": "0",
                },
            },
            "items": [
                {
                    "id": "item-mock-001",
                    "name": "Pizza Calabresa",
                    "quantity": 1,
                    "unitPrice": "45.90",
                    "totalPrice": "45.90",
                }
            ],
        },
        {
            "id": "ifood-order-mock-002",
            "reference": "MOCK-ORDER-002",
            "createdAt": "2026-04-29T12:05:00Z",
            "orderStatus": "PREPARATION_STARTED",
            "order": {
                "id": "ifood-order-mock-002",
                "status": "PREPARATION_STARTED",
                "total": {
                    "grossValue": "82.00",
                    "commission": "14.00",
                    "platformDiscount": "5.00",
                    "storeDiscount": "0",
                },
            },
            "items": [
                {
                    "id": "item-mock-002",
                    "name": "Combo Executivo",
                    "quantity": 1,
                    "unitPrice": "82.00",
                    "totalPrice": "82.00",
                }
            ],
        },
        {
            "id": "ifood-order-mock-003",
            "reference": "MOCK-ORDER-003",
            "createdAt": "2026-04-29T12:10:00Z",
            "orderStatus": "CANCELLED",
            "order": {
                "id": "ifood-order-mock-003",
                "status": "CANCELLED",
                "total": {
                    "grossValue": "31.50",
                    "commission": "0",
                    "platformDiscount": "0",
                    "storeDiscount": "0",
                },
            },
            "items": [
                {
                    "id": "item-mock-003",
                    "name": "Suco Natural",
                    "quantity": 1,
                    "unitPrice": "31.50",
                    "totalPrice": "31.50",
                }
            ],
        },
    ]
