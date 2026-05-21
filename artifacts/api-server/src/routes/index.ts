import { Router, type IRouter } from "express";
import healthRouter  from "./health";
import marketRouter  from "./market";
import profileRouter from "./profile";
import zonesRouter   from "./zones";

const router: IRouter = Router();

router.use(healthRouter);
router.use("/market",  marketRouter);
router.use("/profile", profileRouter);
router.use("/zones",   zonesRouter);

export default router;
