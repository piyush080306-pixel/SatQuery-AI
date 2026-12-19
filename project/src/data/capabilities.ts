export type TaskType =
  | 'SINGLE_IMAGE_VQA'
  | 'IMAGE_CAPTIONING'
  | 'TEXT_GROUNDED_DETECTION'
  | 'BI_TEMPORAL_CHANGE'
  | 'OPTICAL_SAR_FUSION'
  | 'AGENTIC_QUERY';

export type Modality = 'OPTICAL' | 'MULTISPECTRAL' | 'SAR' | 'UNKNOWN';

export type ExecutionStatus = 'COMPLETED' | 'RUNNING' | 'UNAVAILABLE' | 'FAILED';

export type StepStatus =
  | 'COMPLETED'
  | 'RUNNING'
  | 'SKIPPED'
  | 'UNAVAILABLE'
  | 'FAILED'
  | 'PENDING';

export type EvidenceKind =
  | 'bbox'
  | 'mask'
  | 'change_map'
  | 'text'
  | 'image'
  | 'geojson'
  | 'metric';

export interface CapabilityModel {
  id: string;
  name: string;
  version: string;
  type: string;
  modalities: string[];
  checkpoint: string;
  available: boolean;
  device: string;
}

export interface Capability {
  id: string;
  task: TaskType;
  icon: string;
  title: string;
  tagline: string;
  description: string;
  inputs: string;
  models: string[];
  flow: { label: string; detail: string }[];
}

export interface ExecutionStep {
  tool: string;
  status: StepStatus;
  durationMs: number;
  detail?: string;
}

export interface ExecutionTrace {
  executionId: string;
  task: TaskType;
  steps: ExecutionStep[];
  selectedModels: string[];
  status: ExecutionStatus;
  durationMs: number;
  warnings: string[];
}

export interface AnalysisResult {
  task: TaskType;
  answer: string;
  model: string;
  confidence: number | null;
  confidenceBasis?: string | null;
  evidence: { kind: EvidenceKind; label: string; detail: string }[];
  executionStatus: ExecutionStatus;
  warnings: string[];
  errors?: string[];
  analysisId?: string | null;
  trace: ExecutionTrace;
}

export const CAPABILITIES: Capability[] = [
  {
    id: 'vqa',
    task: 'SINGLE_IMAGE_VQA',
    icon: 'MessageSquareText',
    title: 'Visual Question Answering',
    tagline: 'Ask any question about a satellite scene',
    description:
      'Upload an optical or multispectral image and ask a natural-language question. A remote-sensing vision-language model grounds its answer in the image content.',
    inputs: '1 optical / multispectral image + question',
    models: ['GeoChat-VLM', 'RS-VQA Adapter'],
    flow: [
      { label: 'Retrieve image', detail: 'Fetch + validate modality' },
      { label: 'Prepare inputs', detail: 'Tile, normalize, tokenize' },
      { label: 'VLM inference', detail: 'GeoChat forward pass' },
      { label: 'Evidence + answer', detail: 'Calibrated confidence' },
    ],
  },
  {
    id: 'captioning',
    task: 'IMAGE_CAPTIONING',
    icon: 'Captions',
    title: 'Scene Captioning',
    tagline: 'Rich descriptions of land cover and structure',
    description:
      'Generates a concise caption and a detailed scene description, identifying dominant land-cover categories where the captioning model supports them.',
    inputs: '1 optical / multispectral image',
    models: ['RS-Captioner', 'GeoChat-VLM'],
    flow: [
      { label: 'Load image', detail: 'Rasterio + band select' },
      { label: 'Encode', detail: 'Vision encoder features' },
      { label: 'Decode caption', detail: 'Beam search, length-penalized' },
      { label: 'Categorize', detail: 'Land-cover tag extraction' },
    ],
  },
  {
    id: 'grounding',
    task: 'TEXT_GROUNDED_DETECTION',
    icon: 'Crosshair',
    title: 'Text-Guided Grounding',
    tagline: 'Locate objects from a phrase',
    description:
      'Provide a text query like "locate the water body" and receive bounding boxes with detection scores, an annotated overlay, and pixel coordinates.',
    inputs: '1 image + object query',
    models: ['GeoChat-Grounding', 'RS-ReferringDetector'],
    flow: [
      { label: 'Parse query', detail: 'Object phrase extraction' },
      { label: 'Grounding model', detail: 'Region proposal + score' },
      { label: 'Annotate', detail: 'Bounding-box overlay render' },
      { label: 'Georeference', detail: 'Pixel → CRS when available' },
    ],
  },
  {
    id: 'change',
    task: 'BI_TEMPORAL_CHANGE',
    icon: 'GitCompareArrows',
    title: 'Bi-Temporal Change Detection',
    tagline: 'Compare two observations of the same place',
    description:
      'A Siamese U-Net extracts features from both images through a shared encoder, compares them, and produces a pixel-level change probability map and binary mask.',
    inputs: '2 temporal images (same area)',
    models: ['Siamese-U-Net', 'ChangeFormer (alt.)'],
    flow: [
      { label: 'Pair validation', detail: 'CRS + overlap + dates' },
      { label: 'Align', detail: 'Reproject + resample + crop' },
      { label: 'Siamese inference', detail: 'Shared-encoder diff' },
      { label: 'Change map', detail: 'Probability + binary mask' },
    ],
  },
  {
    id: 'fusion',
    task: 'OPTICAL_SAR_FUSION',
    icon: 'Blend',
    title: 'Optical-SAR Cross-Modal Fusion',
    tagline: 'Joint analysis across sensors',
    description:
      'A dual-encoder architecture extracts optical and SAR features separately, fuses them through cross-attention, and produces joint predictions leveraging both modalities.',
    inputs: '1 optical + 1 SAR (co-registered)',
    models: ['DualEncoder-FusionNet', 'CrossAttn-Head'],
    flow: [
      { label: 'Modality check', detail: 'OPTICAL + SAR verified' },
      { label: 'Dual encode', detail: 'Independent modality encoders' },
      { label: 'Cross-attention', detail: 'Feature fusion block' },
      { label: 'Joint predict', detail: 'Fused output head' },
    ],
  },
  {
    id: 'agent',
    task: 'AGENTIC_QUERY',
    icon: 'BrainCircuit',
    title: 'Agentic Orchestration',
    tagline: 'The controller picks the right workflow',
    description:
      'An agentic controller analyzes your query and images, classifies the task, selects compatible specialist models, executes them in sequence, and integrates the evidence.',
    inputs: 'Natural-language query + image(s)',
    models: ['AgentController', '+ specialist models'],
    flow: [
      { label: 'Query analysis', detail: 'Intent + task classification' },
      { label: 'Plan', detail: 'Workflow + model selection' },
      { label: 'Execute', detail: 'Sequential tool calls' },
      { label: 'Integrate', detail: 'Evidence + trace + answer' },
    ],
  },
];

export const MODELS: CapabilityModel[] = [
  {
    id: 'geochat-vlm',
    name: 'GeoChat-VLM',
    version: '1.0-remote-sensing',
    type: 'Vision-Language',
    modalities: ['OPTICAL', 'MULTISPECTRAL'],
    checkpoint: 'checkpoints/vqa/geochat-lora.pt',
    available: true,
    device: 'auto (GPU/CPU)',
  },
  {
    id: 'rs-captioner',
    name: 'RS-Captioner',
    version: '0.9-lora',
    type: 'Captioning',
    modalities: ['OPTICAL', 'MULTISPECTRAL'],
    checkpoint: 'checkpoints/captioning/rs-captioner.pt',
    available: true,
    device: 'auto (GPU/CPU)',
  },
  {
    id: 'geochat-grounding',
    name: 'GeoChat-Grounding',
    version: '1.0-grounding',
    type: 'Grounding',
    modalities: ['OPTICAL', 'MULTISPECTRAL'],
    checkpoint: 'checkpoints/grounding/geo-grounding.pt',
    available: true,
    device: 'auto (GPU/CPU)',
  },
  {
    id: 'siamese-unet',
    name: 'Siamese-U-Net',
    version: '0.8-cd',
    type: 'Change Detection',
    modalities: ['OPTICAL', 'MULTISPECTRAL', 'SAR'],
    checkpoint: 'checkpoints/change_detection/siamese-unet.pt',
    available: true,
    device: 'auto (GPU/CPU)',
  },
  {
    id: 'changeformer',
    name: 'ChangeFormer',
    version: '0.7-alt',
    type: 'Change Detection',
    modalities: ['OPTICAL', 'MULTISPECTRAL'],
    checkpoint: 'checkpoints/change_detection/changeformer.pt',
    available: false,
    device: 'GPU recommended',
  },
  {
    id: 'fusion-net',
    name: 'DualEncoder-FusionNet',
    version: '0.6-fusion',
    type: 'Optical-SAR Fusion',
    modalities: ['OPTICAL', 'SAR'],
    checkpoint: 'checkpoints/optical_sar/fusion-net.pt',
    available: true,
    device: 'auto (GPU/CPU)',
  },
];

export const METRICS = [
  { benchmark: 'BigEarthNet.txt', task: 'Adaptation', metric: 'LoRA fine-tune validation', value: 'Tracked', note: 'Before/after comparison' },
  { benchmark: 'VRSBench', task: 'Caption / Ground / VQA', metric: 'BLEU · METEOR · CIDEr · IoU · Acc@0.5', value: 'Logged', note: 'Official splits' },
  { benchmark: 'RSVQA', task: 'VQA', metric: 'Official accuracy protocol', value: 'Logged', note: 'Presence / count / spatial' },
  { benchmark: 'CDVQA', task: 'Change VQA', metric: 'Temporal accuracy', value: 'Logged', note: 'Change descriptions' },
];

export const SAMPLE_QUERIES = [
  'Describe the dominant land-cover types in this image.',
  'Locate all water bodies and estimate their extent.',
  'What changes are visible between these two dates?',
  'Identify built-up areas using the optical and SAR pair.',
  'How many distinct agricultural parcels are visible?',
];
