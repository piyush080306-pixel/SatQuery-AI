/*
# SatQuery AI — Unique constraints + seed model registry and sample imagery

## Purpose
1. Adds unique constraints on model_registry.model_name and
   satellite_images.filename so seed inserts are idempotent.
2. Populates `model_registry` with the six specialist remote-sensing models.
3. Populates `satellite_images` with three sample scenes for the console.

## Security
- No RLS changes. Inserts bypass RLS (migration role).
- `ON CONFLICT ... DO NOTHING` makes re-runs safe across rebuilds.
*/

ALTER TABLE model_registry
  ADD CONSTRAINT model_registry_model_name_key UNIQUE (model_name);

ALTER TABLE satellite_images
  ADD CONSTRAINT satellite_images_filename_key UNIQUE (filename);

INSERT INTO model_registry (model_name, model_type, model_version, checkpoint_path, supported_modalities, supported_tasks, availability_status, device, description)
VALUES
  ('GeoChat-VLM', 'Vision-Language', '1.0-remote-sensing', 'checkpoints/vqa/geochat-lora.pt',
   ARRAY['OPTICAL','MULTISPECTRAL'], ARRAY['SINGLE_IMAGE_VQA','IMAGE_CAPTIONING'],
   'AVAILABLE', 'auto (GPU/CPU)',
   'Remote-sensing-adapted vision-language model for VQA and scene understanding. LoRA fine-tuned on BigEarthNet.txt.')
  ON CONFLICT (model_name) DO NOTHING;

INSERT INTO model_registry (model_name, model_type, model_version, checkpoint_path, supported_modalities, supported_tasks, availability_status, device, description)
VALUES
  ('RS-Captioner', 'Captioning', '0.9-lora', 'checkpoints/captioning/rs-captioner.pt',
   ARRAY['OPTICAL','MULTISPECTRAL'], ARRAY['IMAGE_CAPTIONING'],
   'AVAILABLE', 'auto (GPU/CPU)',
   'Remote-sensing image captioning model producing short captions, detailed scene descriptions, and land-cover categories.')
  ON CONFLICT (model_name) DO NOTHING;

INSERT INTO model_registry (model_name, model_type, model_version, checkpoint_path, supported_modalities, supported_tasks, availability_status, device, description)
VALUES
  ('GeoChat-Grounding', 'Grounding', '1.0-grounding', 'checkpoints/grounding/geo-grounding.pt',
   ARRAY['OPTICAL','MULTISPECTRAL'], ARRAY['TEXT_GROUNDED_DETECTION'],
   'AVAILABLE', 'auto (GPU/CPU)',
   'Text-guided grounding model returning bounding boxes with detection scores and annotated overlays.')
  ON CONFLICT (model_name) DO NOTHING;

INSERT INTO model_registry (model_name, model_type, model_version, checkpoint_path, supported_modalities, supported_tasks, availability_status, device, description)
VALUES
  ('Siamese-U-Net', 'Change Detection', '0.8-cd', 'checkpoints/change_detection/siamese-unet.pt',
   ARRAY['OPTICAL','MULTISPECTRAL','SAR'], ARRAY['BI_TEMPORAL_CHANGE'],
   'AVAILABLE', 'auto (GPU/CPU)',
   'Siamese U-Net with shared-weight encoder for bi-temporal change detection. Produces pixel-level change probability maps.')
  ON CONFLICT (model_name) DO NOTHING;

INSERT INTO model_registry (model_name, model_type, model_version, checkpoint_path, supported_modalities, supported_tasks, availability_status, device, description)
VALUES
  ('ChangeFormer', 'Change Detection', '0.7-alt', 'checkpoints/change_detection/changeformer.pt',
   ARRAY['OPTICAL','MULTISPECTRAL'], ARRAY['BI_TEMPORAL_CHANGE'],
   'UNAVAILABLE', 'GPU recommended',
   'Transformer-based change detection alternative. Offline: no trained checkpoint present. Not used for inference.')
  ON CONFLICT (model_name) DO NOTHING;

INSERT INTO model_registry (model_name, model_type, model_version, checkpoint_path, supported_modalities, supported_tasks, availability_status, device, description)
VALUES
  ('DualEncoder-FusionNet', 'Optical-SAR Fusion', '0.6-fusion', 'checkpoints/optical_sar/fusion-net.pt',
   ARRAY['OPTICAL','SAR'], ARRAY['OPTICAL_SAR_FUSION'],
   'AVAILABLE', 'auto (GPU/CPU)',
   'Dual-encoder cross-attention fusion network for joint optical-SAR analysis. Independent modality encoders + fusion head.')
  ON CONFLICT (model_name) DO NOTHING;

INSERT INTO satellite_images (filename, format, modality, width, height, band_count, crs, resolution, acquisition_date, metadata, storage_path)
VALUES
  ('scene_0421.tif', 'GEOTIFF', 'OPTICAL', 1024, 1024, 4, 'EPSG:32643', 10.0, '2024-05-12',
   '{"bands":["R","G","B","NIR"],"sensor":"Sentinel-2","cloud_cover":3.2,"tags":["agriculture","river","settlement"]}'::jsonb,
   'storage/uploads/scene_0421.tif')
  ON CONFLICT (filename) DO NOTHING;

INSERT INTO satellite_images (filename, format, modality, width, height, band_count, crs, resolution, acquisition_date, metadata, storage_path)
VALUES
  ('scene_0788_sar.tif', 'GEOTIFF', 'SAR', 1024, 1024, 2, 'EPSG:32643', 10.0, '2024-05-15',
   '{"bands":["VV","VH"],"sensor":"Sentinel-1","polarization":"VV+VH","representation":"dB"}'::jsonb,
   'storage/uploads/scene_0788_sar.tif')
  ON CONFLICT (filename) DO NOTHING;

INSERT INTO satellite_images (filename, format, modality, width, height, band_count, crs, resolution, acquisition_date, metadata, storage_path)
VALUES
  ('scene_0421_t2.tif', 'GEOTIFF', 'OPTICAL', 1024, 1024, 4, 'EPSG:32643', 10.0, '2024-09-08',
   '{"bands":["R","G","B","NIR"],"sensor":"Sentinel-2","cloud_cover":1.8,"tags":["agriculture","river","settlement"]}'::jsonb,
   'storage/uploads/scene_0421_t2.tif')
  ON CONFLICT (filename) DO NOTHING;
