import { Container } from "inversify";
import { EtcdService } from "./etcd-service";
import { diId } from "./di-types";

const container: Container = new Container();

container.bind<EtcdService>(diId.etcdService).to(EtcdService).inSingletonScope()

export { container }