-- =============================================================================
-- Voice Invoice — sample catalog (18 products, 10 parties). Idempotent.
-- aliases hold how the owner may SAY the name (Hindi / Marathi / Devanagari).
-- Canonical names stay English; every saved invoice uses these names.
-- =============================================================================

INSERT INTO products (sku, name, category, unit, hsn_code, gst_rate, sale_price, purchase_price, stock_qty, reorder_level, aliases) VALUES
 ('FRT-UREA-45', 'Urea 45kg',               'Fertilizer', 'bag',    '31021000',  5.00,  270.00,  250.00, 120, 30, '["urea","yuriya","युरिया"]'),
 ('FRT-DAP-50',  'DAP 50kg',                'Fertilizer', 'bag',    '31053000',  5.00, 1350.00, 1280.00,  80, 25, '["dap","di ap","डीएपी","डी ए पी"]'),
 ('FRT-MOP-50',  'MOP Potash 50kg',         'Fertilizer', 'bag',    '31042000',  5.00, 1700.00, 1620.00,  40, 15, '["mop","potash","पोटॅश","पोटाश"]'),
 ('FRT-MHD-50',  'Mahadhan 10:26:26 50kg',  'Fertilizer', 'bag',    '31052000',  5.00, 1450.00, 1370.00,  60, 20, '["mahadhan","mahadan","महाधन"]'),
 ('FRT-NPK-1',   'NPK 19:19:19 1kg',        'Fertilizer', 'packet', '31052000', 18.00,  220.00,  190.00,  90, 20, '["npk","एनपीके"]'),
 ('FRT-ZNS-5',   'Zinc Sulphate 5kg',       'Fertilizer', 'packet', '28332990', 18.00,  650.00,  590.00,  35, 10, '["zinc","zink","जिंक"]'),
 ('FRT-VRM-5',   'Vermicompost 5kg',        'Fertilizer', 'packet', '31010099',  0.00,  180.00,  150.00,  70, 15, '["vermicompost","vermi","गांडूळ खत","केंचुआ खाद"]'),
 ('PST-NEXA-5',  'Nexa 5kg',                'Pesticide',  'packet', '38089199', 18.00,  200.00,  165.00,  60, 15, '["nexa","necsa","नेक्सा"]'),
 ('PST-NEXA-10', 'Nexa 10kg',               'Pesticide',  'packet', '38089199', 18.00,  380.00,  320.00,  45, 10, '["nexa","necsa","नेक्सा"]'),
 ('PST-GLY-1',   'Glyphosate 1L',           'Pesticide',  'bottle', '38089340', 18.00,  480.00,  410.00,  50, 12, '["glyphosate","glyphos","ग्लायफोसेट"]'),
 ('PST-CHL-500', 'Chlorpyrifos 500ml',      'Pesticide',  'bottle', '38089199', 18.00,  360.00,  300.00,  55, 12, '["chlorpyrifos","chloro","क्लोरपायरीफॉस"]'),
 ('PST-MAN-1',   'Mancozeb 1kg',            'Pesticide',  'packet', '38089290', 18.00,  420.00,  355.00,  48, 12, '["mancozeb","mankozeb","मॅन्कोझेब","मैंकोजेब"]'),
 ('PST-IMI-100', 'Imidacloprid 100ml',      'Pesticide',  'bottle', '38089199', 18.00,  310.00,  255.00,  65, 15, '["imidacloprid","imida","इमिडाक्लोप्रिड"]'),
 ('PST-NEEM-1',  'Neem Oil 1L',             'Pesticide',  'bottle', '15159091', 12.00,  540.00,  470.00,  30, 10, '["neem oil","neem","कडुनिंब तेल","नीम तेल"]'),
 ('SED-COT-450', 'Cotton Seed Hybrid 450g', 'Seed',       'packet', '12072010',  0.00,  864.00,  780.00, 100, 30, '["cotton seed","kapas beej","कापूस बियाणे","कपास बीज"]'),
 ('SED-SOY-30',  'Soybean Seed 30kg',       'Seed',       'bag',    '12019000',  0.00, 3200.00, 2950.00,  25, 10, '["soybean","soyabean","soya","सोयाबीन"]'),
 ('EQP-SPR-16',  'Sprayer Pump 16L',        'Equipment',  'pcs',    '84243090', 18.00, 2400.00, 2050.00,  14,  4, '["sprayer","spray pump","फवारणी पंप","स्प्रेयर"]'),
 ('EQP-DRP-100', 'Drip Pipe 100m',          'Equipment',  'roll',   '39172390', 18.00, 1850.00, 1620.00,  18,  5, '["drip pipe","drip","ठिबक","ड्रिप पाइप"]')
ON CONFLICT (sku) DO NOTHING;

INSERT INTO parties (name, party_type, phone, gstin, city, aliases) VALUES
 ('Rahul Patil',           'CUSTOMER', '9822001101', NULL,              'Pune',       '["rahul","राहुल","राहुल पाटील"]'),
 ('Vanita Deshmukh',       'CUSTOMER', '9822001102', NULL,              'Nashik',     '["vanita","wanita","banita","vinita","वनिता"]'),
 ('Amit Sharma',           'CUSTOMER', '9822001103', NULL,              'Indore',     '["amit","अमित","अमित शर्मा"]'),
 ('Sunita Kulkarni',       'CUSTOMER', '9822001104', NULL,              'Kolhapur',   '["sunita","sunitha","सुनीता","सुनिता"]'),
 ('Ganesh Jadhav',         'CUSTOMER', '9822001105', NULL,              'Satara',     '["ganesh","गणेश","गणेश जाधव"]'),
 ('Mohan Lal',             'CUSTOMER', '9822001106', NULL,              'Bhopal',     '["mohan","mohanlal","मोहन","मोहनलाल"]'),
 ('Sharma Traders',        'SUPPLIER', '9822002201', '27ABCDE1234F1Z5', 'Pune',       '["sharma","sharma trader","शर्मा ट्रेडर्स"]'),
 ('Kisan Agro Suppliers',  'SUPPLIER', '9822002202', '27AAKCK4321M1Z2', 'Nashik',     '["kisan agro","kisan","किसान ॲग्रो","किसान एग्रो"]'),
 ('Mahadhan Distributors', 'SUPPLIER', '9822002203', '27AAMCM7788R1Z9', 'Aurangabad', '["mahadhan distributors","mahadhan dealer","महाधन डिस्ट्रीब्युटर्स"]'),
 ('Patil Fertilizers',     'SUPPLIER', '9822002204', '27AAPCP5566L1ZB', 'Sangli',     '["patil fertilizers","patil khad","पाटील फर्टिलायझर्स"]')
ON CONFLICT (name, party_type) DO NOTHING;

-- =============================================================================
-- Firm, party states / credit limits, and one opening batch per product (idempotent)
-- =============================================================================
INSERT INTO firm_settings (id, firm_name, gstin, state_code) VALUES (1, 'Demo Agro Traders', '27AAAAA0000A1Z5', '27')
ON CONFLICT (id) DO NOTHING;

UPDATE parties SET gst_state_code = '23' WHERE gst_state_code IS NULL AND city IN ('Indore', 'Bhopal');
UPDATE parties SET gst_state_code = '27' WHERE gst_state_code IS NULL;
UPDATE parties SET credit_limit = CASE name WHEN 'Vanita Deshmukh' THEN 10000 ELSE 50000 END
WHERE party_type = 'CUSTOMER' AND credit_limit IS NULL;

INSERT INTO stock_batches (product_id, batch_no, exp_date, mrp, purchase_rate, sale_rate_cash, sale_rate_credit, sale_rate_outlet)
SELECT p.id, 'OPEN-' || p.sku,
       CASE WHEN p.category = 'Equipment' THEN DATE '2099-12-31' ELSE DATE '2027-12-31' END,
       p.sale_price, p.purchase_price, p.sale_price, p.sale_price, p.sale_price
FROM products p
WHERE NOT EXISTS (SELECT 1 FROM stock_batches b WHERE b.product_id = p.id)
ON CONFLICT DO NOTHING;

INSERT INTO stock_movements (product_id, batch_id, movement_type, qty_change, balance_after)
SELECT b.product_id, b.id, 'OPENING', p.stock_qty, p.stock_qty
FROM stock_batches b JOIN products p ON p.id = b.product_id
WHERE b.batch_no = 'OPEN-' || p.sku
  AND NOT EXISTS (SELECT 1 FROM stock_movements m WHERE m.batch_id = b.id);

-- =============================================================================
-- Masters: default stock location, categories, units (idempotent; same as migration 003)
-- =============================================================================
INSERT INTO stock_locations (name, default_purchase, default_sales)
SELECT 'Main Godown', TRUE, TRUE WHERE NOT EXISTS (SELECT 1 FROM stock_locations);

INSERT INTO categories (name) SELECT DISTINCT category FROM products ON CONFLICT DO NOTHING;
INSERT INTO units (name)      SELECT DISTINCT unit     FROM products ON CONFLICT DO NOTHING;

UPDATE stock_movements SET location_id = (SELECT MIN(id) FROM stock_locations) WHERE location_id IS NULL;
UPDATE invoices        SET location_id = (SELECT MIN(id) FROM stock_locations) WHERE location_id IS NULL;

-- Account groups 1-28 and the fixed ledgers are created by migrations/004_acc_group_ledger.sql
