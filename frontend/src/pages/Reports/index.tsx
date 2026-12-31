import { FileBarChart2 } from "lucide-react";
import { AppShell } from "@/components/layout";
import { Card, CardContent, EmptyState } from "@/components/ui";

export function ReportsPage(): JSX.Element {
  return (
    <AppShell title="Reports" breadcrumb="Exports">
      <Card>
        <CardContent>
          <EmptyState
            icon={<FileBarChart2 className="h-5 w-5" />}
            title="Reports"
            description="Generate, preview, and export reproducible HTML, PDF, JSON, and CSV evaluation reports here."
          />
        </CardContent>
      </Card>
    </AppShell>
  );
}

export default ReportsPage;
