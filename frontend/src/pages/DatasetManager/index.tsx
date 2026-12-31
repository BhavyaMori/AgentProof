import { Database } from "lucide-react";
import { AppShell } from "@/components/layout";
import { Card, CardContent, EmptyState } from "@/components/ui";

export function DatasetManagerPage(): JSX.Element {
  return (
    <AppShell title="Dataset Manager" breadcrumb="Datasets">
      <Card>
        <CardContent>
          <EmptyState
            icon={<Database className="h-5 w-5" />}
            title="Dataset Manager"
            description="Upload, validate, SHA-256 hash, tag, and browse CSV, JSON, and JSONL evaluation datasets here."
          />
        </CardContent>
      </Card>
    </AppShell>
  );
}

export default DatasetManagerPage;
