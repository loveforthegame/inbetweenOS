import { Composition } from 'remotion';
import { Main } from './Main';
import { TOTAL } from './tokens';

export const Root: React.FC = () => (
  <Composition
    id="Promo"
    component={Main}
    durationInFrames={TOTAL}
    fps={30}
    width={1920}
    height={1080}
  />
);
