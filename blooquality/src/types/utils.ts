/**
 * Little utility to force a type to be all optional or all defined
 * Its use for groups of react props
 */
export type AllOrNothing<T> = { [K in keyof T]?: undefined } | T;
