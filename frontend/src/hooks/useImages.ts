import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { imagesApi, type UploadImageOptions } from "../services/endpoints";
import { queryKeys } from "./queryKeys";
import { useConsoleStore } from "../store/consoleStore";

/** Server-side library of uploaded images. */
export function useImages(params?: { modality?: string; limit?: number; offset?: number }) {
  return useQuery({
    queryKey: queryKeys.images(params),
    queryFn: () => imagesApi.list(params),
    staleTime: 5_000,
  });
}

export function useImage(imageId: string | null) {
  return useQuery({
    queryKey: queryKeys.image(imageId ?? ""),
    queryFn: () => imagesApi.get(imageId as string),
    enabled: Boolean(imageId),
  });
}

/** Upload mutations that also register the result in the console session. */
export function useImageUpload() {
  const client = useQueryClient();
  const addImage = useConsoleStore((s) => s.addImage);
  const addImages = useConsoleStore((s) => s.addImages);

  const upload = useMutation({
    mutationFn: ({ file, options }: { file: File; options?: UploadImageOptions }) =>
      imagesApi.upload(file, options),
    onSuccess: (data) => {
      addImage(data.image, data.validation);
      client.invalidateQueries({ queryKey: ["images"] });
    },
  });

  const uploadPair = useMutation({
    mutationFn: ({
      fileA,
      fileB,
      options,
    }: {
      fileA: File;
      fileB: File;
      options?: UploadImageOptions;
    }) => imagesApi.uploadPair(fileA, fileB, options),
    onSuccess: (data) => {
      addImages(data.images);
      client.invalidateQueries({ queryKey: ["images"] });
    },
  });

  const remove = useMutation({
    mutationFn: (imageId: string) => imagesApi.remove(imageId),
    onSuccess: () => client.invalidateQueries({ queryKey: ["images"] }),
  });

  return { upload, uploadPair, remove };
}
