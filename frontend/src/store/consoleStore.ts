/**
 * Console session state: images uploaded during this session, the active
 * observation, the benchmark-mode toggle and the most recent agent result.
 * Server-owned data (history, models, evaluation) lives in React Query.
 */
import { create } from "zustand";
import type { AnalysisResult, ImageRead, ValidationInfo } from "../types/api";

export interface SessionImage extends ImageRead {
  validation?: ValidationInfo;
}

interface ConsoleState {
  images: SessionImage[];
  activeImageId: string | null;
  benchmarkMode: boolean;
  lastQuery: string;
  lastResult: AnalysisResult | null;
  isRunning: boolean;

  addImage: (image: ImageRead, validation?: ValidationInfo) => void;
  addImages: (images: ImageRead[]) => void;
  removeImage: (imageId: string) => void;
  clearImages: () => void;
  setActiveImage: (imageId: string | null) => void;
  setBenchmarkMode: (value: boolean) => void;
  setLastQuery: (query: string) => void;
  setLastResult: (result: AnalysisResult | null) => void;
  setRunning: (value: boolean) => void;
}

export const useConsoleStore = create<ConsoleState>((set) => ({
  images: [],
  activeImageId: null,
  benchmarkMode: false,
  lastQuery: "",
  lastResult: null,
  isRunning: false,

  addImage: (image, validation) =>
    set((state) => {
      const without = state.images.filter((i) => i.id !== image.id);
      const next = [...without, { ...image, validation }];
      return { images: next, activeImageId: state.activeImageId ?? image.id };
    }),

  addImages: (images) =>
    set((state) => {
      const merged = [...state.images];
      for (const image of images) {
        const index = merged.findIndex((i) => i.id === image.id);
        if (index >= 0) merged[index] = { ...merged[index], ...image };
        else merged.push(image);
      }
      return { images: merged, activeImageId: state.activeImageId ?? merged[0]?.id ?? null };
    }),

  removeImage: (imageId) =>
    set((state) => {
      const next = state.images.filter((i) => i.id !== imageId);
      return {
        images: next,
        activeImageId: state.activeImageId === imageId ? (next[0]?.id ?? null) : state.activeImageId,
      };
    }),

  clearImages: () => set({ images: [], activeImageId: null }),

  setActiveImage: (imageId) => set({ activeImageId: imageId }),
  setBenchmarkMode: (value) => set({ benchmarkMode: value }),
  setLastQuery: (query) => set({ lastQuery: query }),
  setLastResult: (result) => set({ lastResult: result }),
  setRunning: (value) => set({ isRunning: value }),
}));
