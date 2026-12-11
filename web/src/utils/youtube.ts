export function youtubeEmbedUrl(videoId: string, startSeconds: number | null): string | null {
  if (!/^[\w-]{11}$/.test(videoId) || startSeconds === null || !Number.isSafeInteger(startSeconds) || startSeconds < 0) {
    return null;
  }

  const url = new URL(`https://www.youtube-nocookie.com/embed/${videoId}`);
  url.searchParams.set('start', String(startSeconds));
  url.searchParams.set('playsinline', '1');
  url.searchParams.set('autoplay', '1');
  return url.href;
}
