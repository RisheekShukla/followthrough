import Link from "next/link";

export default function NotFoundPage() {
  return (
    <div className="rounded-lg border border-dashed border-line bg-surface p-8 text-center">
      <p className="font-medium">We could not find that email</p>
      <p className="mt-1 text-sm text-muted">
        It may have been removed, or the link is wrong.{" "}
        <Link href="/dashboard/messages" className="text-accent underline">
          Back to all messages
        </Link>
      </p>
    </div>
  );
}
