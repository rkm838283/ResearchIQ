import { useEffect, useState } from "react";
import { api } from "../services/api";

export default function ProtectedImage({ src, alt }) {
  const [objectUrl, setObjectUrl] = useState("");
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let active = true;
    let loadedUrl = "";
    setObjectUrl("");
    setError("");
    api.figure(src)
      .then((blob) => {
        loadedUrl = URL.createObjectURL(blob);
        if (active) setObjectUrl(loadedUrl);
        else URL.revokeObjectURL(loadedUrl);
      })
      .catch((imageError) => {
        if (active) setError(imageError.message);
      });
    return () => {
      active = false;
      if (loadedUrl) URL.revokeObjectURL(loadedUrl);
    };
  }, [src, retry]);

  if (error) {
    return (
      <div className="image-load-error" role="alert">
        <span>Could not display this figure ({error}).</span>
        <button type="button" onClick={() => setRetry((attempt) => attempt + 1)}>
          Retry
        </button>
      </div>
    );
  }
  if (!objectUrl) return <div className="image-loading" aria-label="Loading figure" />;
  return (
    <img
      src={objectUrl}
      alt={alt}
      loading="lazy"
      onError={(event) => {
        URL.revokeObjectURL(event.currentTarget.src);
        setError("the returned file is not a valid image");
      }}
    />
  );
}
