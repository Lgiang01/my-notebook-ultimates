export type ContextPack = {
  id: string;
  name: string;
  allowedProviderModes: Array<"local" | "private-lan" | "external">;
};
