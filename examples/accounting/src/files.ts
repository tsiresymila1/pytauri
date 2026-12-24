// Reading files the user picks: a data URL for images, the raw base64 for documents.
export const readDataUrl = (file: File) =>
  new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("le fichier n'a pas pu être lu"));
    reader.readAsDataURL(file);
  });

export const readBase64 = async (file: File) => {
  const url = await readDataUrl(file);
  return url.slice(url.indexOf(",") + 1);
};
