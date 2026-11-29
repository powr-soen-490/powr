-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Issue #194: remove schema nothing uses, from databases created before 01_init.sql dropped it.
-- Every script in db/ runs again on each migrate, so both statements only act when the table
-- or column is still there.

-- Replaced by pos_credentials and pos_connections; no code ever read or wrote it.
DROP TABLE IF EXISTS pos_integrations;

-- powr doesn't track stock: the stakeholder dropped inventory.
ALTER TABLE ingredients DROP COLUMN IF EXISTS current_stock_on_hand;
