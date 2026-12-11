import { useLanguage } from '../i18n/LanguageProvider';
import { useContext, type ReactNode } from 'react';
import { OnlineContext } from '../utils/connection';

type VideoLinkProps = {
  href: string;
  className: string;
  title?: string;
  children: ReactNode;
};

export function VideoLink({ href, className, title, children }: VideoLinkProps) {
  const { t } = useLanguage();
  const online = useContext(OnlineContext);
  if (!online) {
    return (
      <span className={`${className} video-unavailable`} role="link" aria-disabled="true" title={t('El vídeo requiere Internet')}>
        {children}<span className="video-offline-note">{t('Sin Internet')}</span>
      </span>
    );
  }
  return <a href={href} target="_blank" rel="noopener noreferrer" className={className} title={title}>{children}</a>;
}
