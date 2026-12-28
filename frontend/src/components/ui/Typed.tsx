/** What people type themselves can be a link: one endless word stretches neither the table nor its row. */
export const Typed = ({ children }: { children: string }) => (
  <span className="line-clamp-3 [overflow-wrap:anywhere]">{children}</span>
);
