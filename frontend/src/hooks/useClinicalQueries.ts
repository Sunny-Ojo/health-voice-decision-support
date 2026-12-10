/**
 * TanStack Query hooks for clinical backend state (SRP + automatic cache & reconnect sync).
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  deleteGuideline,
  fetchHealth,
  ingestGuidelinePdf,
  listGuidelines,
  queryGuidance,
} from "@/lib/api";

export const CLINICAL_QUERY_KEYS = {
  health: ["clinical", "health"] as const,
  guidelines: ["clinical", "guidelines"] as const,
};

export function useHealthQuery() {
  return useQuery({
    queryKey: CLINICAL_QUERY_KEYS.health,
    queryFn: fetchHealth,
  });
}

export function useGuidelinesQuery() {
  return useQuery({
    queryKey: CLINICAL_QUERY_KEYS.guidelines,
    queryFn: listGuidelines,
  });
}

export function useIngestGuidelineMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ file, title }: { file: File; title?: string }) =>
      ingestGuidelinePdf(file, title),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: CLINICAL_QUERY_KEYS.guidelines });
    },
  });
}

export function useDeleteGuidelineMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: string) => deleteGuideline(documentId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: CLINICAL_QUERY_KEYS.guidelines });
    },
  });
}

export function useGuidanceQueryMutation() {
  return useMutation({
    mutationFn: (question: string) => queryGuidance(question),
  });
}
