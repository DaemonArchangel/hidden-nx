//========= Copyright Valve Corporation, All rights reserved. ============//
//
// Purpose: 
//
// $NoKeywords: $
//
// Unique ID generation
//=============================================================================//

#include "tier0/platform.h"

#ifdef IS_WINDOWS_PC
#include <windows.h> // UUIDCreate
#else
#include "checksum_crc.h"
#endif
#include "tier1/uniqueid.h"
#include "tier1/utlbuffer.h"
#if defined(__ANDROID__) && defined(__aarch64__)
#include "uniqueid_core_nx.h"
#include <time.h>

namespace
{
// The pinned NX wrapper does not expose getrandom/getentropy. Derive a
// best-effort module/process namespace without perturbing gameplay RNG.
uint64_t ObjectNamespace()
{
    timespec wall = {}, monotonic = {};
    if (clock_gettime(CLOCK_REALTIME, &wall) || clock_gettime(CLOCK_MONOTONIC, &monotonic))
        abort();
    using hidden_nx_id::Mix;
    return Mix(uint64_t(wall.tv_sec)) ^ Mix(uint64_t(wall.tv_nsec)) ^
           Mix(uint64_t(monotonic.tv_sec) * UINT64_C(1000000000) + uint64_t(monotonic.tv_nsec)) ^
           Mix(reinterpret_cast<uintptr_t>(&ObjectNamespace));
}
}
#endif

//-----------------------------------------------------------------------------
// Creates a new unique id
//-----------------------------------------------------------------------------
void CreateUniqueId( UniqueId_t *pDest )
{
#ifdef IS_WINDOWS_PC
	Assert( sizeof( UUID ) == sizeof( *pDest ) );
	UuidCreate( (UUID *)pDest );
#elif defined(__ANDROID__) && defined(__aarch64__)
    static hidden_nx_id::Generator ids(ObjectNamespace());
    ids.Next(pDest ? pDest->m_Value : nullptr);
#else
	// X360/linux TBD: Need a real UUID Implementation
	Q_memset( pDest, 0, sizeof( UniqueId_t ) );
#endif
}


//-----------------------------------------------------------------------------
// Creates a new unique id from a string representation of one
//-----------------------------------------------------------------------------
bool UniqueIdFromString( UniqueId_t *pDest, const char *pBuf, int nMaxLen )
{
#if defined(__ANDROID__) && defined(__aarch64__)
    if (!pDest)
        return false;
    if (!pBuf || nMaxLen < 0)
    {
        InvalidateUniqueId(pDest);
        return false;
    }
    return hidden_nx_id::Parse(pDest->m_Value, pBuf,
        nMaxLen ? static_cast<size_t>(nMaxLen) : strlen(pBuf));
#else
	if ( nMaxLen == 0 )
	{
		nMaxLen = Q_strlen( pBuf );
	}

	char *pTemp = (char*)stackalloc( nMaxLen + 1 );
	V_strncpy( pTemp, pBuf, nMaxLen + 1 );
	--nMaxLen;
	while( (nMaxLen >= 0) && isspace( pTemp[nMaxLen] ) )
	{
		--nMaxLen;
	}
	pTemp[ nMaxLen + 1 ] = 0;

	while( *pTemp && isspace( *pTemp ) )
	{
		++pTemp;
	}

#ifdef IS_WINDOWS_PC
	Assert( sizeof( UUID ) == sizeof( *pDest ) );

	if ( RPC_S_OK != UuidFromString( (unsigned char *)pTemp, (UUID *)pDest ) )
	{
		InvalidateUniqueId( pDest );
		return false;
	}
#else
	// X360TBD: Need a real UUID Implementation
	// For now, use crc to generate a unique ID from the UUID string.
	Q_memset( pDest, 0, sizeof( UniqueId_t ) );
	if ( nMaxLen > 0 )
	{
		CRC32_t crc;
		CRC32_Init( &crc );
		CRC32_ProcessBuffer( &crc, pBuf, nMaxLen );
		CRC32_Final( &crc );
		Q_memcpy( pDest, &crc, sizeof( CRC32_t ) );
	}
#endif

	return true;
#endif
}

//-----------------------------------------------------------------------------
// Sets an object ID to be an invalid state
//-----------------------------------------------------------------------------
void InvalidateUniqueId( UniqueId_t *pDest )
{
	Assert( pDest );
	memset( pDest, 0, sizeof( UniqueId_t ) );
}

bool IsUniqueIdValid( const UniqueId_t &id )
{
	UniqueId_t invalidId;
	memset( &invalidId, 0, sizeof( UniqueId_t ) );
	return !IsUniqueIdEqual( invalidId, id );
}

bool IsUniqueIdEqual( const UniqueId_t &id1, const UniqueId_t &id2 )
{
	return memcmp( &id1, &id2, sizeof( UniqueId_t ) ) == 0; 
}

void UniqueIdToString( const UniqueId_t &id, char *pBuf, int nMaxLen )
{
#if defined(__ANDROID__) && defined(__aarch64__)
    if (nMaxLen > 0)
        hidden_nx_id::Format(id.m_Value, pBuf, static_cast<size_t>(nMaxLen));
#else
	pBuf[ 0 ] = 0;

// X360TBD: Need a real UUID Implementation
#ifdef IS_WINDOWS_PC
	UUID *self = ( UUID * )&id;

	unsigned char *outstring = NULL;

	UuidToString( self, &outstring );
	if ( outstring && *outstring )
	{
		Q_strncpy( pBuf, (const char *)outstring, nMaxLen );
		RpcStringFree( &outstring );
	}
#endif
#endif
}

void CopyUniqueId( const UniqueId_t &src, UniqueId_t *pDest )
{
	memcpy( pDest, &src, sizeof( UniqueId_t ) );
}

bool Serialize( CUtlBuffer &buf, const UniqueId_t &src )
{
#if defined(__ANDROID__) && defined(__aarch64__)
    if (buf.IsText())
    {
        char text[37];
        if (!hidden_nx_id::Format(src.m_Value, text, sizeof(text)))
            return false;
        buf.PutString(text);
    }
    else
        buf.Put(&src, sizeof(src));
    return buf.IsValid();
#else
// X360TBD: Need a real UUID Implementation
#ifdef IS_WINDOWS_PC
	if ( buf.IsText() )
	{
		UUID *pId = ( UUID * )&src;

		unsigned char *outstring = NULL;

		UuidToString( pId, &outstring );
		if ( outstring && *outstring )
		{
			buf.PutString( (const char *)outstring );
			RpcStringFree( &outstring );
		}
		else
		{
			buf.PutChar( '\0' );
		}
	}
	else
	{
		buf.Put( &src, sizeof(UniqueId_t) );
	}
	return buf.IsValid();
#else
	return false;
#endif
#endif
}

bool Unserialize( CUtlBuffer &buf, UniqueId_t &dest )
{
#if defined(__ANDROID__) && defined(__aarch64__)
    UniqueId_t value = {};
    if (buf.IsText())
    {
        // Reject malformed or overlong tokens before any truncated parse.
        if (buf.PeekStringLength() != 37)
        {
            InvalidateUniqueId(&dest);
            return false;
        }
        char text[37];
        buf.GetStringManualCharCount(text, sizeof(text));
        if (!buf.IsValid() || !UniqueIdFromString(&value, text, sizeof(text)))
        {
            InvalidateUniqueId(&dest);
            return false;
        }
    }
    else
        buf.Get(&value, sizeof(value));
    if (!buf.IsValid())
    {
        InvalidateUniqueId(&dest);
        return false;
    }
    CopyUniqueId(value, &dest);
    return true;
#else
	if ( buf.IsText() )
	{
		int nTextLen = buf.PeekStringLength();
		char *pBuf = (char*)stackalloc( nTextLen );
		buf.GetStringManualCharCount( pBuf, nTextLen );
		UniqueIdFromString( &dest, pBuf, nTextLen );
	}
	else
	{
		buf.Get( &dest, sizeof(UniqueId_t) );
	}
	return buf.IsValid();
#endif
}



