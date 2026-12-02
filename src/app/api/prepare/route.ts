import { z } from "zod";
import { authenticated, checkOrigin, failure, reserveQuery } from "@/lib/http";
import { prepareRetrievalQuery } from "@/lib/providers";
export const maxDuration = 30;
const inputSchema = z.object({ query: z.string().trim().min(1).max(2000) });
// One English retrieval query shared by the four lab strategies.
export async function POST(request: Request) {
  try {
    checkOrigin(request);
    const { db } = await authenticated();
    const { query } = inputSchema.parse(await request.json());
    await reserveQuery(db);
    return Response.json(await prepareRetrievalQuery(query), {
      headers: { "Cache-Control": "private, no-store" },
    });
  } catch (error) {
    return failure(error);
  }
}
