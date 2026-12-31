-- Two columns that were added after the first release. Run once when finance_chat_messages was made without them.
-- Change the catalog and schema when yours differ (APP_CATALOG, APP_SCHEMA). NOT TESTED on Databricks.
ALTER TABLE lakehouse_mvpai.aiops.finance_chat_messages ADD COLUMNS (
  cached_input_tokens INT COMMENT 'Part of input_tokens read from the prompt cache',
  reasoning_tokens    INT COMMENT 'Part of output_tokens used for reasoning'
);
