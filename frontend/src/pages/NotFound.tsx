import { FileSearch } from "lucide-react";
import { Link } from "react-router-dom";

import { Card, EmptyState, linkButtonClass } from "../components/ui";

export default function NotFound() {
  return (
    <Card>
      <EmptyState
        icon={FileSearch}
        title="Page not found"
        description="The page you are looking for doesn't exist."
        action={
          <Link to="/" className={linkButtonClass("primary")}>
            Back to overview
          </Link>
        }
      />
    </Card>
  );
}
