export type InboxItem = {
  id: string;
  title: string;
  status: "unprocessed" | "triaged" | "saved" | "archived";
};

export async function listInboxItems(): Promise<InboxItem[]> {
  return [];
}
