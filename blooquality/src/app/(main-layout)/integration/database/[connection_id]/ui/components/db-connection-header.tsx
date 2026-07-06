"use client";

import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatRemainingTime } from "@/lib/utils/dates";
import { Clock, Loader2, LogOut } from "lucide-react";
import { disconnectDatabase } from "@/app/(main-layout)/integration/database/[connection_id]/actions/db-connection.actions";
import { useRouter } from "next/navigation";
import { toast } from "sonner";

type DbConnectionHeaderProps = {
  dbInfo: {
    db: string;
    engine: string;
    expires_at: string;
    connection_id: string;
  };
};

export function DbConnectionHeader({ dbInfo }: DbConnectionHeaderProps) {
  const router = useRouter();

  const [remainingTime, setRemainingTime] = useState("");
  const [isDisconnecting, setIsDisconnecting] = useState(false);

  useEffect(() => {
    const interval = setInterval(() => {
      const remainingTime = formatRemainingTime(new Date(dbInfo.expires_at));
      setRemainingTime(remainingTime);
    }, 1000);

    return () => clearInterval(interval);
  }, [dbInfo.expires_at]);

  const handleDisconnect = async () => {
    setIsDisconnecting(true);
    const res = await disconnectDatabase(dbInfo.connection_id);
    if (res.ok) {
      toast.success("Base de datos desconectada correctamente");
      router.push("/integration/database");
    } else {
      toast.error("Ha ocurrido un error al desconectar la base de datos");
    }

    setIsDisconnecting(false);
  };

  return (
    <div className="flex items-center justify-between">
      <div className="flex items-center gap-2">
        <div className="size-2 bg-green-600 rounded-full" />
        <div className="flex flex-wrap items-center gap-1">
          <p className="text-sm font-medium dark:text-white">{dbInfo.db}</p>
          <div className="size-1 bg-muted-foreground rounded-full" />
          <p className="text-sm font-medium text-muted-foreground">
            {dbInfo.engine}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        {remainingTime ? (
          <Badge
            variant="secondary"
            className="flex items-center gap-2 text-xs"
          >
            <Clock className="size-2" />
            <span>{remainingTime}</span>
          </Badge>
        ) : (
          <Loader2 className="size-4 animate-spin" />
        )}

        <Button
          className="flex items-center gap-2 min-w-[120px]"
          onClick={handleDisconnect}
          disabled={isDisconnecting}
        >
          {isDisconnecting ? (
            <Loader2 className="size-4 animate-spin" />
          ) : (
            <>
              <LogOut className="size-4" />
              Desconectar
            </>
          )}
        </Button>
      </div>
    </div>
  );
}
