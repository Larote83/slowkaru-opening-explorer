import { useContext, type ReactNode } from 'react';
import { OnlineContext } from '../utils/connection';

type VideoLinkProps = {
  href: string;
  className: string;
  title?: string;
  children: ReactNode;
};

export function VideoLink({ href, className, title, children }: VideoLinkProps) {
  const online = useContext(OnlineContext);
  if (!online) {
    return (
      <span className={`${className} video-unavailable`} role="link" aria-disabled="true" title="El vídeo requiere Internet">
        {children}<span className="video-offline-note">Sin Internet</span>
      </span>
    );
  }
  return <a href={href} target="_blank" rel="noopener noreferrer" className={className} title={title}>{children}</a>;
}
