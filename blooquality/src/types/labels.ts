/**
 * Little utility to check validity of the labels for each internal entity type
 */
type Labels<T, V = string> = {
  [K in keyof T]: V;
};