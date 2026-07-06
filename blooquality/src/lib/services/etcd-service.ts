import { Etcd3 } from "etcd3";
import { injectable } from "inversify";
import { LRUCache } from "lru-cache";
import { getConfig } from "../server/envConf";

@injectable()
export class EtcdService {
	private readonly client: Etcd3 = new Etcd3({
		hosts: [getConfig().ETCD_HOST],
		auth: this.getCredentials(),
	});

	private getCredentials(){
		const {ETCD_USER, ETCD_PASS} = getConfig()
		if(ETCD_USER && ETCD_PASS){
			return {
				username: ETCD_USER,
				password: ETCD_PASS
			}
		}
		return undefined
	}

	private readonly cache = new LRUCache({
		max: 100,
		ttl: 1000 * 60 * 60,
		updateAgeOnGet: false,
	});

	async getKeyJson(key: string): Promise<Record<string, unknown>> {
		let val = this.cache.get(key);
		if (!val) {
			val = (await this.client.get(key).json()) || {};
			this.cache.set(key, val);
		}
		return val;
	}
}
