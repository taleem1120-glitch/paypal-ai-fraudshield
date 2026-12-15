import Resolver from "@forge/resolver";
import {fixtureRequest} from "./hosted-fixture.mjs";
const resolver = new Resolver();
resolver.define("fixtureRequest", ({payload}) => fixtureRequest(payload));
export const handler = resolver.getDefinitions();
