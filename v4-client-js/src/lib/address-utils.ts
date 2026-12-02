import { fromBech32, toHex } from '@cosmjs/encoding';
import { getAddress } from 'ethers';

import { INJECTIVE_BECH32_PREFIX } from './constants';

const ETH_ADDRESS_BYTE_LENGTH = 20;

export function validateInjectiveAddress(address: string): boolean {
  try {
    const { prefix, data } = fromBech32(address);
    return prefix === INJECTIVE_BECH32_PREFIX && data.length === ETH_ADDRESS_BYTE_LENGTH;
  } catch (error) {
    return false;
  }
}

/**
 * Injective accounts use ethsecp256k1 (coin type 60), so the bech32 data is the EVM address.
 * @returns the EIP-55 checksummed 0x address
 */
export function getInjectiveEvmAddress(injectiveAddress: string): string {
  if (!validateInjectiveAddress(injectiveAddress)) {
    throw new Error(`Invalid injective address: ${injectiveAddress}`);
  }
  return getAddress(`0x${toHex(fromBech32(injectiveAddress).data)}`);
}
