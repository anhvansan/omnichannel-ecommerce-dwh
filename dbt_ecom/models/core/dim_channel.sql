/*
  Model: dim_channel
  Grain (R5): 1 row = 1 sales channel (channel_code).
*/

select
    'shopee' as channel_code,
    'Shopee' as channel_name,
    true as has_platform_fee_data
union all
select
    'tiktok' as channel_code,
    'TikTok Shop' as channel_name,
    false as has_platform_fee_data
