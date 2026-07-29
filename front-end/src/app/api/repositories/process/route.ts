import { NextResponse } from "next/server";
import { z } from "zod";
import { prisma } from "@/lib/prisma";
import { analyzeGithubRepository } from "@/lib/backend";
import { requireSession } from "@/lib/auth";

const schema = z.object({
  name: z.string().min(1),
  githubUrl: z.string().url()
});

export async function POST(request: Request) {
  try {
    await requireSession();

    const body = schema.parse(await request.json());
    const result = await analyzeGithubRepository({
      name: body.name,
      githubUrl: body.githubUrl
    });

    const analysisId = result.analysis_id ?? result.analysisId;
    if (!analysisId) {
      return NextResponse.json(
        { success: false, error: "El backend no devolvió analysis_id", backendResult: result },
        { status: 502 }
      );
    }

    const profileType =
      result.repository_profile?.profile_type ??
      result.profile?.profile_type ??
      result.profile_type ??
      null;

    const chunksCount =
      result.chunks_count ??
      result.chunk_count ??
      null;

    const repository = await prisma.repository.upsert({
      where: { analysisId },
      update: {
        name: body.name,
        githubUrl: body.githubUrl,
        profileType,
        chunksCount,
        status: "READY"
      },
      create: {
        analysisId,
        name: body.name,
        githubUrl: body.githubUrl,
        profileType,
        chunksCount,
        status: "READY"
      }
    });

    return NextResponse.json({ success: true, repository, backendResult: result });
  } catch (error) {
    return NextResponse.json(
      { success: false, error: error instanceof Error ? error.message : "Unexpected error" },
      { status: 500 }
    );
  }
}
