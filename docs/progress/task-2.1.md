# Progress — Task 2.1: Khảo sát khóa đơn & phân loại cột tiền

- **Trạng thái:** `[x]` Done
- **Ngày hoàn thành:** 2026-12-07

## Kết quả truy vấn khảo sát trên BigQuery (`ecom_raw`)

```text
=== 1_shopee_money_classification ===
{'n_multi_item_orders': 4422, 'escrow_varies': 0, 'commission_varies': 0, 'service_varies': 0, 'transaction_varies': 0, 'seller_disc_varies': 0, 'shopee_disc_varies': 0, 'voucher_seller_varies': 0, 'voucher_shopee_varies': 0, 'actual_ship_varies': 0, 'est_ship_varies': 0, 'ret_ship_varies': 0, 'total_order_val_varies': 0, 'buyer_total_varies': 0, 'orig_price_varies': 3321, 'model_disc_price_varies': 2505}

=== 2_tiktok_money_classification ===
{'n_multi_item_orders': 18781, 'total_amount_varies': 0, 'sub_total_varies': 0, 'order_orig_price_varies': 0, 'seller_disc_varies': 0, 'platform_disc_varies': 0, 'ship_fee_varies': 0, 'orig_ship_fee_varies': 3, 'ship_seller_disc_varies': 0, 'ship_platform_disc_varies': 3, 'tax_amount_varies': 0, 'product_tax_varies': 0, 'shipping_tax_varies': 0, 'small_order_fee_varies': 0, 'retail_deliv_fee_varies': 0, 'insurance_fee_varies': 0, 'item_sale_price_varies': 10293, 'item_orig_price_varies': 9790, 'item_plat_disc_varies': 6777, 'item_sell_disc_varies': 10052}

=== 3_shopee_collisions ===
{'distinct_orders_base': 19718, 'distinct_orders_with_shop': 19718, 'real_collisions_base': 2, 'real_collisions_zero_vnd': 0, 'real_collisions_with_shop': 2, 'total_zero_vnd_rows': 5553}

=== 4_tiktok_collisions ===
{'distinct_orders_base': 85259, 'distinct_orders_with_shop': 85259, 'collisions_by_row_idx_base': 107, 'collisions_by_upd_row_idx_base': 3, 'collisions_zero_vnd': 80, 'collisions_by_row_idx_with_shop': 107, 'total_zero_vnd_rows': 1056}

=== 5_null_rates_package_tracking ===
{'source': 'tiktok_orders', 'col_name': 'tracking_number', 'total_rows': 102000, 'null_or_empty_rows': 15237, 'null_pct': 14.94}
{'source': 'shopee_orders', 'col_name': 'package_number', 'total_rows': 25546, 'null_or_empty_rows': 254, 'null_pct': 0.99}
```

## Deliverables
- [docs/adr/002-entity-resolution-and-dedup.md](file:///d:/omnichannel-ecommerce-dwh/docs/adr/002-entity-resolution-and-dedup.md)
- [docs/data_dictionary.md](file:///d:/omnichannel-ecommerce-dwh/docs/data_dictionary.md)
