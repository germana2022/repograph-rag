import { NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { deleteBackendRepository } from "@/lib/backend";
import { requireSession } from "@/lib/auth";

export async function DELETE(
  _request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    await requireSession();

    const { id } = await params;
    const repository = await prisma.repository.findUnique({ where: { id } });

    if (!repository) {
      return NextResponse.json({ success: false, error: "Repositorio no encontrado" }, { status: 404 });
    }

    await deleteBackendRepository(repository.analysisId);
    await prisma.repository.delete({ where: { id } });

    return NextResponse.json({ success: true });
  } catch (error) {
    return NextResponse.json(
      { success: false, error: error instanceof Error ? error.message : "Unexpected error" },
      { status: 500 }
    );
  }
}
