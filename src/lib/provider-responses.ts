import { z } from "zod";

const contentPart = z
  .object({
    type: z.string(),
    text: z.string().optional(),
  })
  .refine((part) => part.type !== "output_text" || part.text !== undefined, {
    message: "Output text must contain a string",
  });
export const responseEnvelope = z.object({
  status: z.string(),
  output: z
    .array(
      z.object({
        type: z.string(),
        content: z.array(contentPart).optional(),
      }),
    )
    .default([]),
  usage: z
    .object({ cost: z.number().finite().nullable().optional() })
    .catchall(z.unknown())
    .default({}),
});
export function responseText(data: z.infer<typeof responseEnvelope>): string {
  return data.output
    .filter((item) => item.type === "message")
    .flatMap((item) => item.content ?? [])
    .filter((part) => part.type === "output_text")
    .map((part) => part.text)
    .join("");
}
export const embeddingEnvelope = z.object({
  data: z
    .array(z.object({ embedding: z.array(z.number().finite()).length(768) }))
    .min(1),
  usage: z.record(z.string(), z.unknown()).default({}),
});
export const rerankingEnvelope = z.object({
  indices: z.array(z.number().int().nonnegative()),
});
