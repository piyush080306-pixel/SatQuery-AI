/*
# SatQuery AI — Core Schema

## Purpose
Creates the core data model for the SatQuery AI remote-sensing analysis platform:
registered AI models, uploaded satellite imagery, analysis runs, their execution
traces, benchmark evaluation results, and generated PDF reports.

## Architecture decision — single-tenant (no auth)
The SatQuery AI frontend does not present a sign-in screen; it is a shared
demonstration/research console. All policies therefore target `anon, authenticated`
so the anon-key frontend client can read and write its own data. There are no
user_id columns and no foreign keys to auth.users.

## New tables
1. `model_registry` — catalog of specialist remote-sensing AI models (VQA,
   captioning, grounding, change detection, optical-SAR fusion). Seeded by
   migration 002. Columns: name, type, version, checkpoint path, supported
   modalities/tasks (text[]), availability status, device, description.
2. `satellite_images` — metadata for uploaded sample imagery. Columns:
   filename, format, modality, dimensions, bands, crs, resolution, acquisition
   date, bounding geometry (geometry), raw metadata (jsonb).
3. `analyses` — a single analysis run (VQA, captioning, grounding, change
   detection, fusion, or agentic query). Columns: query, task type, status,
   input image ids (text[]), selected models (text[]), result (jsonb),
   confidence, warnings (text[]), processing duration.
4. `execution_traces` — the auditable step-by-step trace for an analysis.
   Foreign key to analyses. Columns: execution steps (jsonb), model versions
   (jsonb), duration, warnings, errors.
5. `evaluation_results` — benchmark evaluation metric rows. Columns:
   dataset name, model name, metric name/value, split, evaluation date.
6. `reports` — generated analysis reports. Foreign key to analyses. Columns:
   report path, format, generated_at.

## Indexes
- satellite_images: modality, format
- analyses: task_type, status, created_at desc
- execution_traces: analysis_id
- evaluation_results: dataset_name, model_name
- reports: analysis_id

## Security
- RLS enabled on every table.
- All tables grant SELECT, INSERT, UPDATE, DELETE to `anon, authenticated`
  because this is a single-tenant shared app (no sign-in).
- Policies use `USING (true)` / `WITH CHECK (true)` because all data is
  intentionally public/shared within the console.
- No service_role grant (no edge functions touch these tables in this phase).

## Notes
1. `bounding_geometry` uses PostGIS geometry type; the extension is enabled
   via `CREATE EXTENSION IF NOT EXISTS postgis`.
2. All timestamps default to now() in UTC.
3. jsonb columns store flexible structured payloads (metadata, result, steps).
*/

CREATE EXTENSION IF NOT EXISTS postgis;

-- 1. model_registry
CREATE TABLE IF NOT EXISTS model_registry (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  model_name text NOT NULL,
  model_type text NOT NULL,
  model_version text NOT NULL DEFAULT '0.1',
  checkpoint_path text,
  supported_modalities text[] NOT NULL DEFAULT '{}',
  supported_tasks text[] NOT NULL DEFAULT '{}',
  availability_status text NOT NULL DEFAULT 'UNAVAILABLE',
  device text NOT NULL DEFAULT 'auto',
  description text,
  created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE model_registry ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON model_registry TO anon, authenticated;

DROP POLICY IF EXISTS "anon_select_models" ON model_registry;
CREATE POLICY "anon_select_models" ON model_registry FOR SELECT
  TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "anon_insert_models" ON model_registry;
CREATE POLICY "anon_insert_models" ON model_registry FOR INSERT
  TO anon, authenticated WITH CHECK (true);
DROP POLICY IF EXISTS "anon_update_models" ON model_registry;
CREATE POLICY "anon_update_models" ON model_registry FOR UPDATE
  TO anon, authenticated USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS "anon_delete_models" ON model_registry;
CREATE POLICY "anon_delete_models" ON model_registry FOR DELETE
  TO anon, authenticated USING (true);

-- 2. satellite_images
CREATE TABLE IF NOT EXISTS satellite_images (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  filename text NOT NULL,
  format text NOT NULL,
  modality text NOT NULL DEFAULT 'UNKNOWN',
  width integer,
  height integer,
  band_count integer,
  crs text,
  resolution numeric,
  acquisition_date date,
  bounding_geometry geometry,
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  storage_path text,
  uploaded_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_satellite_images_modality ON satellite_images (modality);
CREATE INDEX IF NOT EXISTS idx_satellite_images_format ON satellite_images (format);

ALTER TABLE satellite_images ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON satellite_images TO anon, authenticated;

DROP POLICY IF EXISTS "anon_select_images" ON satellite_images;
CREATE POLICY "anon_select_images" ON satellite_images FOR SELECT
  TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "anon_insert_images" ON satellite_images;
CREATE POLICY "anon_insert_images" ON satellite_images FOR INSERT
  TO anon, authenticated WITH CHECK (true);
DROP POLICY IF EXISTS "anon_update_images" ON satellite_images;
CREATE POLICY "anon_update_images" ON satellite_images FOR UPDATE
  TO anon, authenticated USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS "anon_delete_images" ON satellite_images;
CREATE POLICY "anon_delete_images" ON satellite_images FOR DELETE
  TO anon, authenticated USING (true);

-- 3. analyses
CREATE TABLE IF NOT EXISTS analyses (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  query text NOT NULL,
  task_type text NOT NULL,
  status text NOT NULL DEFAULT 'PENDING',
  input_image_ids text[] NOT NULL DEFAULT '{}',
  selected_models text[] NOT NULL DEFAULT '{}',
  result jsonb,
  confidence numeric,
  warnings text[] NOT NULL DEFAULT '{}',
  processing_duration_ms integer,
  created_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz
);

CREATE INDEX IF NOT EXISTS idx_analyses_task_type ON analyses (task_type);
CREATE INDEX IF NOT EXISTS idx_analyses_status ON analyses (status);
CREATE INDEX IF NOT EXISTS idx_analyses_created_at ON analyses (created_at DESC);

ALTER TABLE analyses ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON analyses TO anon, authenticated;

DROP POLICY IF EXISTS "anon_select_analyses" ON analyses;
CREATE POLICY "anon_select_analyses" ON analyses FOR SELECT
  TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "anon_insert_analyses" ON analyses;
CREATE POLICY "anon_insert_analyses" ON analyses FOR INSERT
  TO anon, authenticated WITH CHECK (true);
DROP POLICY IF EXISTS "anon_update_analyses" ON analyses;
CREATE POLICY "anon_update_analyses" ON analyses FOR UPDATE
  TO anon, authenticated USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS "anon_delete_analyses" ON analyses;
CREATE POLICY "anon_delete_analyses" ON analyses FOR DELETE
  TO anon, authenticated USING (true);

-- 4. execution_traces
CREATE TABLE IF NOT EXISTS execution_traces (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  analysis_id uuid NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
  execution_steps jsonb NOT NULL DEFAULT '[]'::jsonb,
  model_versions jsonb NOT NULL DEFAULT '{}'::jsonb,
  execution_duration_ms integer,
  warnings text[] NOT NULL DEFAULT '{}',
  errors text[] NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_execution_traces_analysis_id ON execution_traces (analysis_id);

ALTER TABLE execution_traces ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON execution_traces TO anon, authenticated;

DROP POLICY IF EXISTS "anon_select_traces" ON execution_traces;
CREATE POLICY "anon_select_traces" ON execution_traces FOR SELECT
  TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "anon_insert_traces" ON execution_traces;
CREATE POLICY "anon_insert_traces" ON execution_traces FOR INSERT
  TO anon, authenticated WITH CHECK (true);
DROP POLICY IF EXISTS "anon_update_traces" ON execution_traces;
CREATE POLICY "anon_update_traces" ON execution_traces FOR UPDATE
  TO anon, authenticated USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS "anon_delete_traces" ON execution_traces;
CREATE POLICY "anon_delete_traces" ON execution_traces FOR DELETE
  TO anon, authenticated USING (true);

-- 5. evaluation_results
CREATE TABLE IF NOT EXISTS evaluation_results (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  dataset_name text NOT NULL,
  model_name text NOT NULL,
  metric_name text NOT NULL,
  metric_value numeric,
  split_name text NOT NULL DEFAULT 'val',
  evaluation_date timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_eval_results_dataset ON evaluation_results (dataset_name);
CREATE INDEX IF NOT EXISTS idx_eval_results_model ON evaluation_results (model_name);

ALTER TABLE evaluation_results ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON evaluation_results TO anon, authenticated;

DROP POLICY IF EXISTS "anon_select_eval" ON evaluation_results;
CREATE POLICY "anon_select_eval" ON evaluation_results FOR SELECT
  TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "anon_insert_eval" ON evaluation_results;
CREATE POLICY "anon_insert_eval" ON evaluation_results FOR INSERT
  TO anon, authenticated WITH CHECK (true);
DROP POLICY IF EXISTS "anon_update_eval" ON evaluation_results;
CREATE POLICY "anon_update_eval" ON evaluation_results FOR UPDATE
  TO anon, authenticated USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS "anon_delete_eval" ON evaluation_results;
CREATE POLICY "anon_delete_eval" ON evaluation_results FOR DELETE
  TO anon, authenticated USING (true);

-- 6. reports
CREATE TABLE IF NOT EXISTS reports (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  analysis_id uuid NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
  report_path text,
  report_format text NOT NULL DEFAULT 'PDF',
  generated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_reports_analysis_id ON reports (analysis_id);

ALTER TABLE reports ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON reports TO anon, authenticated;

DROP POLICY IF EXISTS "anon_select_reports" ON reports;
CREATE POLICY "anon_select_reports" ON reports FOR SELECT
  TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "anon_insert_reports" ON reports;
CREATE POLICY "anon_insert_reports" ON reports FOR INSERT
  TO anon, authenticated WITH CHECK (true);
DROP POLICY IF EXISTS "anon_update_reports" ON reports;
CREATE POLICY "anon_update_reports" ON reports FOR UPDATE
  TO anon, authenticated USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS "anon_delete_reports" ON reports;
CREATE POLICY "anon_delete_reports" ON reports FOR DELETE
  TO anon, authenticated USING (true);
