import { useEffect } from "react";

export default function useLoad(load, setError) {
  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal).catch(error => {
      if (!controller.signal.aborted) setError(error.response?.data?.detail || error.message);
    });
    return () => controller.abort();
  }, [load, setError]);
}
