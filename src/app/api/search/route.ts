import { authenticated, checkOrigin, failure, reserveQuery } from "@/lib/http";
import { querySchema, retrieve } from "@/lib/retrieval";
import { logRag, withRagTrace } from "@/lib/rag-logging";
export const maxDuration = 120;
export async function POST(request: Request) {
  return withRagTrace(request, () => handleSearch(request));
}
async function handleSearch(request: Request) {
  try {
    checkOrigin(request);
    const { db } = await authenticated();
    const input = querySchema.parse(await request.json());
    logRag(
      "search.input",
      {
        method: input.method,
        snapshot: input.snapshot,
        api: input.api,
        version: input.version,
      },
      { input },
    );
    await reserveQuery(db);
    return Response.json(await retrieve(db, input.query, input.method, input), {
      headers: { "Cache-Control": "private, no-store" },
    });
  } catch (error) {
    logRag("search.error", { error });
    return failure(error);
  }
}
