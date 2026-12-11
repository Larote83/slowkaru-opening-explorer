import { useState } from 'react';
import type { Appearance } from '../types';
import { GameCard } from './GameCard';

const PAGE_SIZE = 12;

interface GameResultsProps {
  items: Appearance[];
  onOpenBoard: (item: Appearance) => void;
  layout: 'cards-grid' | 'cards-stack';
}

export function GameResults({ items, onOpenBoard, layout }: GameResultsProps) {
  const [page, setPage] = useState({ items, index: 0 });
  const index = page.items === items ? page.index : 0;
  const pages = Math.ceil(items.length / PAGE_SIZE);
  const start = index * PAGE_SIZE;

  return (
    <>
      {pages > 1 && (
        <nav className="results-pagination" aria-label="Páginas de resultados">
          <button type="button" className="btn btn-ghost" disabled={index === 0} onClick={() => setPage({ items, index: index - 1 })}>
            Anterior
          </button>
          <span className="muted-sm" role="status">Página {index + 1} de {pages}</span>
          <button type="button" className="btn btn-ghost" disabled={index + 1 >= pages} onClick={() => setPage({ items, index: index + 1 })}>
            Siguiente
          </button>
        </nav>
      )}
      <div className={layout}>
        {items.slice(start, start + PAGE_SIZE).map((item) => (
          <GameCard key={item.appearance_id} item={item} onOpenBoard={onOpenBoard} />
        ))}
      </div>
    </>
  );
}
