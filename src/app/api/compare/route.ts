import { authenticated, checkOrigin, failure, reserveQuery } from "@/lib/http";
import { compareRetrieval, querySchema } from "@/lib/retrieval";
import { withRagTrace } from "@/lib/rag-logging";
export const maxDuration = 120;
const inputSchema = querySchema.omit({ method: true, conversation_id: true });
export async function POST(request: Request) {
  return withRagTrace(request, async () => {
    try {
      checkOrigin(request);
      const { db } = await authenticated();
      const input = inputSchema.parse(await request.json());
      await reserveQuery(db);
      return Response.json(await compareRetrieval(db, input.query, input), {
        headers: { "Cache-Control": "private, no-store" },
      });
    } catch (error) {
      return failure(error);
    }
  });
}
