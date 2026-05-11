import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

type AppSectionPageProps = {
  title: string;
  description: string;
};

export default function AppSectionPage({ title, description }: AppSectionPageProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-slate-600">{description}</p>
      </CardContent>
    </Card>
  );
}
