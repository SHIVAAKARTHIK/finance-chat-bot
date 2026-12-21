-- Evaluation results of the chatbot, for the dashboard. Written by `python -m finchat_agents.eval.run --save`.
-- Columns: text2sql_kit/evaluation/records.py. Print these for the configured location: `... eval.run --print-ddl`
-- NOT TESTED on Databricks: have the admin run them once and report any error.
-- finance_chat_eval_details holds questions, answers and SQL: grant it only to people who may see that data.
CREATE TABLE IF NOT EXISTS lakehouse_mvpai.aiops.finance_chat_eval_runs (
  industry                          STRING,
  client                            STRING,
  environment                       STRING,
  engine                            STRING,
  model                             STRING,
  kit_version                       STRING,
  pack_version                      STRING,
  format_version                    INT,
  run_id                            STRING NOT NULL,
  executed_at                       TIMESTAMP,
  questions                         INT,
  scored                            INT,
  correct                           INT,
  partial                           INT,
  could_not_answer                  INT,
  wrong                             INT,
  errors                            INT,
  correct_percent                   DOUBLE,
  typical_seconds                   DOUBLE,
  slowest_seconds                   DOUBLE,
  average_llm_calls                 DOUBLE,
  average_tokens                    DOUBLE,
  answers_with_unsupported_numbers  INT,
  unstable_cases                    INT,
  CONSTRAINT pk_finance_chat_eval_runs PRIMARY KEY (run_id)
);
CREATE TABLE IF NOT EXISTS lakehouse_mvpai.aiops.finance_chat_eval_records (
  industry                          STRING,
  client                            STRING,
  environment                       STRING,
  engine                            STRING,
  model                             STRING,
  kit_version                       STRING,
  pack_version                      STRING,
  format_version                    INT,
  run_id                            STRING NOT NULL,
  case_id                           STRING NOT NULL,
  repeat_no                         INT NOT NULL,
  executed_at                       TIMESTAMP,
  result                            STRING,
  status                            STRING,
  mode                              STRING,
  unsupported_numbers               INT,
  seconds                           DOUBLE,
  llm_calls                         INT,
  sql_calls                         INT,
  input_tokens                      INT,
  output_tokens                     INT,
  error_type                        STRING,
  CONSTRAINT pk_finance_chat_eval_records PRIMARY KEY (run_id, case_id, repeat_no)
);
CREATE TABLE IF NOT EXISTS lakehouse_mvpai.aiops.finance_chat_eval_details (
  run_id                            STRING NOT NULL,
  case_id                           STRING NOT NULL,
  repeat_no                         INT NOT NULL,
  question                          STRING,
  answer                            STRING,
  sql_text                          STRING,
  note                              STRING,
  CONSTRAINT pk_finance_chat_eval_details PRIMARY KEY (run_id, case_id, repeat_no)
);
