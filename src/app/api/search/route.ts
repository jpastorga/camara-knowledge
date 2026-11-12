import { authenticated, checkOrigin, failure, reserveQuery } from "@/lib/http";
import { querySchema, retrieve } from "@/lib/retrieval";
export const maxDuration = 120;
export async function POST(request: Request) {
  try {
    checkOrigin(request);
    const { db } = await authenticated();
    const input = querySchema.parse(await request.json());
    await reserveQuery(db);
    return Response.json(await retrieve(db, input.query, input.method, input), {
      headers: { "Cache-Control": "private, no-store" },
    });
  } catch (error) {
    return failure(error);
  }
}
