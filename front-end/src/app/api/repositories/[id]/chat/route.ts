import { NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { askRepository } from "@/lib/backend";
import { requireSession } from "@/lib/auth";

export async function POST(
  request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    await requireSession();

    const { id } = await params;
    const body = await request.json();
    const question = String(body.question ?? "").trim();
    const conversationId = String(body.conversationId ?? "");

    if (!question) {
      return NextResponse.json({ success: false, error: "La pregunta es requerida" }, { status: 400 });
    }

    const repository = await prisma.repository.findUnique({ where: { id } });
    if (!repository) {
      return NextResponse.json({ success: false, error: "Repositorio no encontrado" }, { status: 404 });
    }

    let conversation = conversationId
      ? await prisma.conversation.findUnique({ where: { id: conversationId } })
      : null;

    if (!conversation || conversation.repositoryId !== repository.id) {
      conversation = await prisma.conversation.create({
        data: {
          repositoryId: repository.id,
          title: question.slice(0, 80)
        }
      });
    }

    await prisma.message.create({
      data: {
        conversationId: conversation.id,
        role: "user",
        content: question
      }
    });

    const ragResponse = await askRepository({
      analysisId: repository.analysisId,
      question,
      limit: 10
    });

    await prisma.message.create({
      data: {
        conversationId: conversation.id,
        role: "assistant",
        content: ragResponse.answer ?? "",
        sourcesJson: ragResponse.sources ? JSON.stringify(ragResponse.sources) : null,
        warningsJson: ragResponse.warnings ? JSON.stringify(ragResponse.warnings) : null
      }
    });

    await prisma.repository.update({
      where: { id: repository.id },
      data: { lastQuestionAt: new Date() }
    });

    await prisma.conversation.update({
      where: { id: conversation.id },
      data: { updatedAt: new Date() }
    });

    const messages = await prisma.message.findMany({
      where: { conversationId: conversation.id },
      orderBy: { createdAt: "asc" }
    });

    return NextResponse.json({
      success: true,
      messages: messages.map((message) => ({
        id: message.id,
        role: message.role,
        content: message.content,
        sourcesJson: message.sourcesJson,
        warningsJson: message.warningsJson
      }))
    });
  } catch (error) {
    return NextResponse.json(
      { success: false, error: error instanceof Error ? error.message : "Unexpected error" },
      { status: 500 }
    );
  }
}
