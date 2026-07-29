import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import { ChatClient } from "@/components/ChatClient";
import { hostFromUrl, shortId } from "@/lib/format";

export default async function ChatPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;

  const repository = await prisma.repository.findUnique({
    where: { id },
    include: {
      conversations: {
        orderBy: { updatedAt: "desc" },
        include: {
          messages: { orderBy: { createdAt: "asc" } }
        }
      }
    }
  });

  if (!repository) notFound();

  let conversation = repository.conversations[0];

  if (!conversation) {
    conversation = await prisma.conversation.create({
      data: {
        repositoryId: repository.id,
        title: `Chat ${repository.name}`
      },
      include: {
        messages: true
      }
    });
  }

  return (
    <div className="grid" style={{ gap: 20 }}>
      <section>
        <Link className="badge" href="/dashboard">← Dashboard</Link>
        <h1>Chat: {repository.name}</h1>
        <p className="muted">
          {hostFromUrl(repository.githubUrl)} · analysis_id: {shortId(repository.analysisId)}
        </p>
      </section>

      <ChatClient
        repositoryId={repository.id}
        conversationId={conversation.id}
        initialMessages={conversation.messages.map((message) => ({
          id: message.id,
          role: message.role as "user" | "assistant",
          content: message.content,
          sourcesJson: message.sourcesJson,
          warningsJson: message.warningsJson
        }))}
      />
    </div>
  );
}
